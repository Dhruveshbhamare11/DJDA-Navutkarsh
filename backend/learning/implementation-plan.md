# IntentFit Backend — Implementation Status (Steps 1–9)

| Step | Task | Status | File(s) |
|---|---|---|---|
| 1 | Python + Torch CPU + Transformers + FastAPI + Uvicorn | Done | `requirements.txt`, `README.md` |
| 2 | 6 Mock API endpoints (`mode: mock`) | Done | `schemas.py`, `mock_data.py`, `app.py` |
| 3 | CORS + Static serving for `frontend/` | Done | `app.py` |
| 4 | Secret Hider, 8-Desk Map & 5-Step Lane Rules | Done | `security.py`, `routing.py` |
| 5 | Load `testing/replies.json` | Done | `replies_loader.py` |
| 6 | Auto-load `backend/model/` (`mode: model`) | Done | `predictor.py` |
| 7 | Save masked feedback to `corrections.csv` | Done | `storage.py` |
| 8 | Serve `/rushhour` with Harm Score points | Done | `harm_score.py` |
| 9 | Wow features: `Why` (`/why`) & `Flip It` (`/flip`) | Done | `explain.py` |

All 22 unit tests in `backend/tests/` pass.

