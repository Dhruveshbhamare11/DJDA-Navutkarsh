"""Model loader and CPU inference wrapper for Person 1's DistilBERT model/ (Step 6)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import json
import os
from pathlib import Path
import time

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.mock_data import SAMPLE_INTENTS, _mock_probabilities
from backend.routing import get_desk

# Local directory where Person 1's fine-tuned DistilBERT weights are placed.
_DEFAULT_MODEL_DIR = Path(__file__).resolve().parent / "model"
_PREDICT_TIMEOUT_SECS = 5.0
_MAX_CONSECUTIVE_FAILURES = 3
_RECOVERY_INTERVAL_SECS = 30.0


class IntentPredictor:
    """Loads backend/model/ once at startup; enters Safe Mode on load/inference failure."""

    def __init__(self, model_dir: Path | None = None) -> None:
        self.model_dir = model_dir or _DEFAULT_MODEL_DIR
        self.mode: str = "model"
        self.safe_mode: bool = False
        self.manual_safe_mode: bool = False
        self.safe_reason: str = ""
        self.consecutive_failures: int = 0
        self._last_recovery_attempt: float = 0.0
        self.qhat: float = 0.65
        self.temperature: float = 1.0
        self.cutoffs: dict = {}
        self.tokenizer = None
        self.model = None
        self.id2label: dict[int, str] = {}
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._load_if_available()

    @property
    def is_safe_mode(self) -> bool:
        """True when Safe Mode is active either manually or due to model failure/timeout."""
        return self.manual_safe_mode or self.safe_mode

    def set_safe_mode(self, on: bool) -> None:
        """Toggle manual Safe Mode for demos; preserves automatic failure reason if model is missing."""
        self.manual_safe_mode = bool(on)
        if on:
            self.safe_reason = "Safe Mode enabled manually via /safemode."
        elif not self.safe_mode:
            self.safe_reason = ""

    def _load_if_available(self) -> None:
        """Load local HuggingFace model offline; mock is allowed ONLY when INTENTFIT_MOCK=1."""
        if os.getenv("INTENTFIT_MOCK") == "1":
            self.mode = "mock"
            self.safe_mode = False
            self.safe_reason = ""
            return

        config_file = self.model_dir / "config.json"
        if not config_file.is_file():
            self.mode = "model"
            self.safe_mode = True
            self.safe_reason = (
                f"Safe Mode: model missing at {self.model_dir}. "
                "Copy checkpoints/E6_s44/* (config.json, model.safetensors, tokenizer.json, "
                "tokenizer_config.json) and output/router.json into backend/model/."
            )
            print(f"[IntentPredictor] ERROR: {self.safe_reason}")
            return

        try:
            # local_files_only=True guarantees startup works with Wi-Fi off.
            self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), local_files_only=True)
            self.model = AutoModelForSequenceClassification.from_pretrained(
                str(self.model_dir), local_files_only=True
            )
            self.model.eval()
            raw_id2label = getattr(self.model.config, "id2label", {}) or {}
            self.id2label = {int(k): str(v) for k, v in raw_id2label.items()}
            self._load_calibration()
            # Run one warm-up prediction so the first live request does not hit cold-start latency.
            self._run_model_forward("Where is my card?")
            self.mode = "model"
            self.safe_mode = False
            self.safe_reason = ""
        except Exception as exc:
            # Never fall back to mock data silently; enter Safe Mode.
            self.tokenizer = None
            self.model = None
            self.mode = "model"
            self.safe_mode = True
            self.safe_reason = f"Safe Mode: failed to load model ({exc})"
            print(f"[IntentPredictor] ERROR: {self.safe_reason}")

    def _load_calibration(self) -> None:
        """Read T, qhat, cutoffs, and labels from router.json (or calibration/metrics fallback)."""
        for fname in ("router.json", "calibration.json", "metrics.json"):
            fpath = self.model_dir / fname
            if fpath.is_file():
                try:
                    data = json.loads(fpath.read_text(encoding="utf-8"))
                    if not isinstance(data, dict):
                        continue
                    if "qhat" in data:
                        self.qhat = float(data["qhat"])
                    if "T" in data:
                        self.temperature = max(1e-4, float(data["T"]))
                    if isinstance(data.get("cutoffs"), dict):
                        self.cutoffs = data["cutoffs"]
                    if isinstance(data.get("labels"), list) and data["labels"]:
                        self.id2label = {idx: str(lbl) for idx, lbl in enumerate(data["labels"])}
                    if "qhat" in data or "T" in data or "labels" in data:
                        return
                except Exception:
                    pass

    def _run_model_forward(self, masked_message: str) -> dict[str, float]:
        """Run synchronous DistilBERT forward pass on CPU."""
        inputs = self.tokenizer(
            masked_message,
            return_tensors="pt",
            truncation=True,
            max_length=128,
        )
        with torch.no_grad():
            logits = self.model(**inputs).logits[0]
            probs = torch.softmax(logits / self.temperature, dim=-1).tolist()
        return {
            self.id2label.get(idx, f"intent_{idx}"): float(prob)
            for idx, prob in enumerate(probs)
        }

    def _record_failure(self, reason: str) -> None:
        """Enter automatic Safe Mode only after 3 consecutive failures."""
        self.consecutive_failures += 1
        if self.consecutive_failures >= _MAX_CONSECUTIVE_FAILURES:
            self.safe_mode = True
            self.safe_reason = (
                f"Safe Mode: {self.consecutive_failures} consecutive prediction failures ({reason})"
            )
            self._last_recovery_attempt = time.monotonic()

    def predict_probs(self, masked_message: str) -> dict[str, float]:
        """Return {intent_name: probability}; enters Safe Mode after 3 failures and retries every 30s."""
        if self.mode == "mock" and os.getenv("INTENTFIT_MOCK") == "1":
            return _mock_probabilities(masked_message)

        if self.manual_safe_mode or self.model is None or self.tokenizer is None:
            raise RuntimeError(self.safe_reason or "Safe Mode is active")

        if self.safe_mode:
            now = time.monotonic()
            if now - self._last_recovery_attempt < _RECOVERY_INTERVAL_SECS:
                raise RuntimeError(self.safe_reason or "Safe Mode is active")
            self._last_recovery_attempt = now

        t0 = time.perf_counter()
        future = self._executor.submit(self._run_model_forward, masked_message)
        try:
            result = future.result(timeout=_PREDICT_TIMEOUT_SECS)
            elapsed = time.perf_counter() - t0
            if elapsed > _PREDICT_TIMEOUT_SECS:
                msg = f"prediction took {elapsed:.2f}s (> {_PREDICT_TIMEOUT_SECS:.1f}s)"
                self._record_failure(msg)
                raise RuntimeError(msg)
            self.consecutive_failures = 0
            if self.safe_mode:
                self.safe_mode = False
                self.safe_reason = ""
            return result
        except FuturesTimeoutError as exc:
            msg = f"prediction timed out (> {_PREDICT_TIMEOUT_SECS:.1f}s)"
            self._record_failure(msg)
            raise RuntimeError(msg) from exc
        except Exception as exc:
            self._record_failure(str(exc))
            raise RuntimeError(str(exc)) from exc

    def list_intents(self) -> list[dict[str, str]]:
        """Return all known {intent, desk} pairs from loaded model or mock catalog."""
        if self.id2label:
            return [
                {"intent": label, "desk": get_desk(label)}
                for _, label in sorted(self.id2label.items())
            ]
        return SAMPLE_INTENTS

