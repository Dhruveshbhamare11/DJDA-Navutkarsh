"""Model loader and CPU inference wrapper for Person 1's DistilBERT model/ (Step 6)."""

import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.mock_data import SAMPLE_INTENTS, _mock_probabilities
from backend.routing import get_desk

# Local directory where Person 1's fine-tuned DistilBERT weights are placed.
_DEFAULT_MODEL_DIR = Path(__file__).resolve().parent / "model"


class IntentPredictor:
    """Loads backend/model/ once at startup when present; otherwise runs in mock mode."""

    def __init__(self, model_dir: Path | None = None) -> None:
        self.model_dir = model_dir or _DEFAULT_MODEL_DIR
        self.mode: str = "mock"
        self.qhat: float = 0.65
        self.temperature: float = 1.0
        self.cutoffs: dict = {}
        self.tokenizer = None
        self.model = None
        self.id2label: dict[int, str] = {}
        self._load_if_available()

    def _load_if_available(self) -> None:
        """Load local HuggingFace model offline if model_dir contains config.json."""
        config_file = self.model_dir / "config.json"
        # Stay in mock mode until Person 1's model folder is present.
        if not config_file.is_file():
            self.mode = "mock"
            return

        try:
            # local_files_only=True guarantees startup works with Wi-Fi off.
            self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), local_files_only=True)
            self.model = AutoModelForSequenceClassification.from_pretrained(
                str(self.model_dir), local_files_only=True
            )
            # Switch to eval mode so dropout is disabled during inference.
            self.model.eval()
            raw_id2label = getattr(self.model.config, "id2label", {}) or {}
            self.id2label = {int(k): str(v) for k, v in raw_id2label.items()}
            self._load_calibration()
            self.mode = "model"
        except Exception:
            # Fall back to mock mode if weights are incomplete or corrupted.
            self.tokenizer = None
            self.model = None
            self.mode = "mock"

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
                    # Keep default qhat if calibration file cannot be parsed.
                    pass

    def predict_probs(self, masked_message: str) -> dict[str, float]:
        """Return {intent_name: probability} from real DistilBERT or mock fallback."""
        if self.mode != "model" or self.model is None or self.tokenizer is None:
            return _mock_probabilities(masked_message)

        try:
            # Tokenize capped sequence for fast CPU inference.
            inputs = self.tokenizer(
                masked_message,
                return_tensors="pt",
                truncation=True,
                max_length=128,
            )
            # Disable gradient tracking to minimize CPU memory and latency.
            with torch.no_grad():
                logits = self.model(**inputs).logits[0]
                probs = torch.softmax(logits / self.temperature, dim=-1).tolist()
            return {
                self.id2label.get(idx, f"intent_{idx}"): float(prob)
                for idx, prob in enumerate(probs)
            }
        except Exception:
            return _mock_probabilities(masked_message)

    def list_intents(self) -> list[dict[str, str]]:
        """Return all known {intent, desk} pairs from loaded model or mock catalog."""
        if self.mode == "model" and self.id2label:
            return [
                {"intent": label, "desk": get_desk(label)}
                for _, label in sorted(self.id2label.items())
            ]
        return SAMPLE_INTENTS

