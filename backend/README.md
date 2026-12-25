# IntentFit Backend (Person 2)

This folder contains the FastAPI backend for **IntentFit** — a fintech customer-support router that classifies customer messages into 77 banking intents, masks sensitive details, assigns the right support desk, and decides when a human should review the message.

## Step 1: Python Environment Setup

### Prerequisites
- Python 3.13+
- Virtual environment in `backend/.venv`

### Packages Installed
- `fastapi` — web API framework
- `uvicorn` — local ASGI server
- `torch` (CPU) — PyTorch runtime for local model inference
- `transformers` — Hugging Face library to load the fine-tuned DistilBERT model

### Setup & Activation (Windows PowerShell)

1. Create the virtual environment (if not already created):
   ```powershell
   python -m venv backend\.venv
   ```

2. Activate the virtual environment:
   ```powershell
   .\backend\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies (CPU-only PyTorch + web stack):
   ```powershell
   pip install --index-url https://download.pytorch.org/whl/cpu torch
   pip install fastapi uvicorn transformers
   ```

4. Verify installation:
   ```powershell
   python -c "import fastapi, uvicorn, torch, transformers; print('All backend packages ready!')"
   ```

## Next Steps (Roadmap)
- **Step 2:** Build mock API endpoints (`/health`, `/intents`, `/route`, `/answer`, `/feedback`, `/rushhour`) returning `mode: "mock"`.
- **Step 3:** Enable CORS / serve `frontend/` so Person 3 can connect the UI.
- **Step 4:** Add desk mapping, lane rules, and secret masking (`****`).
- **Step 5:** Load replies and questions from `testing/replies.json`.
- **Step 6:** Load Person 1's trained `model/` at startup and switch to `mode: "model"`.
- **Step 7:** Save masked feedback to `corrections.csv`.
- **Step 8:** Serve `/rushhour` from `rush_hour.csv` with Harm Score points.

## Rules & Reminders
- Work only inside `backend/`.
- Never commit `model/`, `.venv/`, or `.env` files to Git.
- Limit incoming messages to 500 characters and always mask card numbers, PINs, and OTPs before saving or returning them.
- Keep source files under 400 lines with clear comments and `try/except` error handling.

