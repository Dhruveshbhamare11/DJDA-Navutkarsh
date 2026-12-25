# Step 1 Learning Notes: Python & Backend Setup

This note explains **everything we did in Step 1**, **what each test/check verified**, and **the important technical terms** in simple language (also useful when judges ask questions).

---

## 1. What Happened in Step 1 (In Simple Words)

Before writing any backend code, we needed a clean, isolated Python workspace with the exact libraries required to run a web server and load an AI model locally.

Here is what we did, step by step:

1. **Checked Python & pip**
   - We checked that Python (`3.13.0`) and `pip` (`26.2.1`) are installed on your laptop.
2. **Created a Virtual Environment (`backend/.venv`)**
   - Instead of installing packages globally on your whole computer, we created a private folder `backend/.venv` just for this project.
3. **Installed the 4 Core Packages**
   - We installed **PyTorch (CPU version)**, **Transformers**, **FastAPI**, and **Uvicorn** inside `backend/.venv`.
   - *Note:* During the first download, `torch` hit a temporary internet connection reset, so we retried just the `torch` install and it succeeded cleanly.
4. **Created Project Setup Files**
   - `backend/requirements.txt`: Lists the 4 packages needed so anyone on the team can install the exact stack.
   - `backend/README.md`: Explains how to activate the environment, verify packages, and follow the backend roadmap.
   - `backend/.gitignore`: Tells Git **not** to upload heavy, private, or generated folders like `.venv/`, `model/`, `.env`, or `corrections.csv` to GitHub.
5. **Ran the Verification Test**
   - We ran a Python one-liner using `backend/.venv/Scripts/python.exe` to import all 4 libraries at once and print their versions.

---

## 2. What the Test Verified

We ran:
```powershell
.\backend\.venv\Scripts\python.exe -c "import fastapi, uvicorn, torch, transformers; print('fastapi:', fastapi.__version__, 'uvicorn:', uvicorn.__version__, 'torch:', torch.__version__, 'transformers:', transformers.__version__)"
```

**Observed output:**
- `fastapi`: `0.168.4`
- `uvicorn`: `0.58.0`
- `torch`: `2.16.0+cpu`
- `transformers`: `5.27.1`

**Why this test matters:**
- It proves all 4 packages are installed **inside `backend/.venv`** (not missing or broken).
- `2.16.0+cpu` confirms PyTorch is the **CPU-only** build, which runs on a normal laptop without needing an NVIDIA GPU.
- Once installed, everything can run **offline (with Wi-Fi off)** on `localhost`.

---

## 3. Core Important Terms Explained Simply

### Virtual Environment (`.venv`)
Think of `.venv` as a **separate sandbox box** for this project's Python libraries. If another project on your laptop needs a different version of a library, they will never clash.

### `pip` and `requirements.txt`
- **`pip`** is Python's package installer (like an app store for Python libraries).
- **`requirements.txt`** is the shopping list of libraries the backend needs.

### `.gitignore`
A checklist of files and folders that Git must **ignore** when you push code. For this hackathon, ignoring `.venv/`, `model/`, and `.env` is critical so you don't trigger bulk-dump warnings or leak secrets.

### FastAPI
The Python framework we use to build our backend **API endpoints** (like `/route`, `/answer`, `/health`, `/intents`, `/feedback`, `/rushhour`). It automatically checks incoming data types and converts Python dictionaries into JSON for the frontend.

### Uvicorn (and ASGI)
- **Uvicorn** is the local web server that actually listens for requests from the frontend (e.g., on `http://127.0.0.1:8000`) and passes them to FastAPI.
- **ASGI** (Asynchronous Server Gateway Interface) is the modern Python standard that lets Uvicorn and FastAPI handle multiple requests smoothly without blocking.

### PyTorch (`torch` CPU)
The deep-learning engine that runs the math behind the AI model. Since Person 2 runs on a normal laptop, we use the **CPU** version instead of the heavy GPU (CUDA) version.

### Hugging Face `transformers` & `DistilBERT`
- **`transformers`** is the library that loads our saved AI model and **tokenizer** (which turns a customer's sentence into numbers the model understands).
- **`DistilBERT`** (`distilbert-base-uncased`) is a smaller, faster version of BERT—ideal for running quickly on a laptop CPU for 77-class banking intent classification.

### `mock` Mode vs `model` Mode
- **`mock` mode (Step 2):** The backend returns fake/sample responses so the frontend team (Person 3) can build the UI immediately without waiting for the trained AI model.
- **`model` mode (Step 6):** Once Person 1 hands over the trained `model/` folder, the backend loads it once at startup and serves real AI predictions.

