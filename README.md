# IntentFit — Harm-Aware Fintech Support Routing

IntentFit routes customer support messages across 77 BANKING77 intents using a fine-tuned DistilBERT model (`distilbert/distilbert-base-uncased`) and a 4-lane harm-reduction policy (`Red Alert`, `One Question`, `Auto Routed`, `Human Review`).

## Project Structure

- `frontend/` — React + Vite + Framer Motion UI/UX (`Customer Chat`, `Agent View`, `Control Room`) with local `@fontsource` fonts and zero runtime internet dependencies.
- `backend/` — FastAPI server serving the fine-tuned model and API contract (`/route`, `/answer`, `/feedback`, `/intents`, `/rushhour`, `/health`).
- `model_training/` — DistilBERT fine-tuning, temperature scaling, and conformal shortlist calibration.
- `testing/` — Evaluation and desk-mapping verification.

## Running the Frontend Locally

```bash
cd frontend
npm install
npm run dev
```

Run tests and linter:

```bash
cd frontend
npm test
npm run lint
npm run build
```
