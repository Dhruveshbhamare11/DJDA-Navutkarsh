# IntentFit Add-On Features: File Upload, Voice Input & Multilingual

All three add-ons share the core IntentFit safety rules: secrets are masked before processing or saving, `red` always wins, files stay under 400 lines, and each feature has an on/off switch in [`backend/features_config.json`](backend/features_config.json).

---

## 1. File Upload (`POST /upload`)

### What It Does
Lets support teams or demos upload a `.txt`, `.csv` (with a `message` column), or text-based `.pdf` (up to **1 MB** and **200 messages**) to route a batch in one click. Files are processed in memory and never saved to disk, and uploaded messages do **not** count toward Repeat-Contact Intelligence.

```mermaid
flowchart TD
  U["Upload .txt / .csv / text .pdf"] --> V{"Valid size <=1MB, <=200 rows, not image/scanned PDF?"}
  V -- No --> ERR["HTTP 400 Clear Error"]
  V -- Yes --> P["Preview Masked Messages"]
  P --> C["Cut >500 chars & Track Cut Rows"]
  C --> R["Route Each via route_message_core (customer_id=None)"]
  R --> S["Sort Red on Top + Count Lanes + Measure ms"]
  S --> CSV["Download CSV (Escape Leading = + - @)"]
```

### Files & Functions
- [`backend/features_config.json`](backend/features_config.json) & [`backend/feature_flags.py`](backend/feature_flags.py) (`is_feature_enabled`)
- [`backend/upload_handler.py`](backend/upload_handler.py) (`parse_uploaded_messages`, `process_upload_batch`)
- [`backend/app.py`](backend/app.py) (`post_upload`)
- [`frontend/src/components/FileUploadView.jsx`](frontend/src/components/FileUploadView.jsx) (`sanitizeCsvCell`, `FileUploadView`)
- [`frontend/src/components/CustomerChatView.jsx`](frontend/src/components/CustomerChatView.jsx) (`Upload File` button in composer)

### How to Demo (Real Output)
1. Open **Customer Chat** and click **Upload File** (or open the **Batch Upload** tab).
2. Select a `.txt` or `.csv` file (e.g., 3 rows including `"Someone stole my phone and used my card 4532 8810 2291 0044"` and a >500-char row).
3. Review the masked preview, click **Route Uploaded Messages**, and observe:
   - `red` row pinned first with `4532 8810 2291 0044` masked to `****`
   - Cut-row notice (`cut_count: 1, cut_rows: [1]`)
   - Lane counts + measured `elapsed_ms`
   - **Download Results CSV** escapes any cell starting with `=`, `+`, `-`, `@` with a leading `'`.

### Measured Speed & Limits
- **Tests:** `5/5` backend tests in [`test_file_upload.py`](backend/learning/tests/test_file_upload.py) and `2/2` CSV-sanitization tests in [`fileUpload.test.js`](frontend/src/utils/fileUpload.test.js) pass.
- **Limits:** Max 1 MB, max 200 messages, images and scanned/image-only PDFs are rejected (no OCR).

### Judge Q&A
- **Q:** *Why reject scanned PDFs instead of running OCR?*
  **A:** OCR adds heavy dependencies and silent text errors; rejecting image-only PDFs upfront prevents misrouting garbled text.
- **Q:** *Why exclude uploads from Repeat-Contact Intelligence?*
  **A:** Batch uploads are historical or multi-customer files; counting them as one caller would falsely trigger 3-contact escalations.

---

## 2. Voice Input (`POST /transcribe`)

### What It Does
Adds a **Language** selector (`English`, `Hindi`, `Marathi`) and a **Mic** button (`MediaRecorder`, max 30 seconds) directly inside the **Customer Chat** input bar. Audio is transcribed locally on CPU using `faster-whisper` (`small`, `int8`), masked (including digits spoken with spaces), placed into the text box for review/editing, and **never** sent automatically.

```mermaid
flowchart TD
  M["Customer Picks Language (EN/HI/MR) & Clicks Mic (<=30s)"] --> REC["Browser MediaRecorder"]
  REC --> API["POST /transcribe -> faster-whisper (small, CPU, int8)"]
  API --> DEL["Delete Temp Audio File in finally:"]
  DEL --> E{"Empty or Failed?"}
  E -- Yes --> TYPE["Ask Customer to Type (Never Guess)"]
  E -- No --> MSK["Mask Secrets + Space-Separated Digits"]
  MSK --> BOX["Populate Text Box -> Customer Reviews & Clicks Send"]
```

### Files & Functions
- [`backend/voice.py`](backend/voice.py) (`mask_transcript_secrets`, `transcribe_audio_bytes`, `get_whisper_model`)
- [`backend/app.py`](backend/app.py) (`post_transcribe`)
- [`frontend/src/components/VoiceMicControl.jsx`](frontend/src/components/VoiceMicControl.jsx) (`VoiceMicControl`)
- [`frontend/src/components/CustomerChatView.jsx`](frontend/src/components/CustomerChatView.jsx) (composer integration)

### How to Demo (Real Output)
1. In **Customer Chat**, select `English`, `Hindi`, or `Marathi` next to the **Mic** button.
2. Click **Mic**, speak a query (e.g., `"Someone stole my card and pin is 9 8 7 6"`), and click **Stop Mic**.
3. The transcript appears in the text box with `9 8 7 6` masked to `****`; edit if needed and click **Send to Support**.

### Measured Speed & Limits
- **Model cache:** `faster-whisper` (`small`, CPU, `int8`) downloaded and verified ready offline (`Whisper small int8 ready!`).
- **Tests:** `4/4` backend tests in [`test_voice.py`](backend/learning/tests/test_voice.py) pass (space-separated digit masking, temp-file deletion, empty-speech `422` handling, feature-flag `503`).
- **Limits:** Requires browser microphone permission; 30-second cap per recording; live voice accuracy should be verified with teammate recordings in English, Hindi, and Marathi on demo hardware.

### Judge Q&A
- **Q:** *Why not auto-send the voice transcript?*
  **A:** Speech recognition can mishear banking amounts or words; letting the customer review and edit first prevents wrong routing.
- **Q:** *Do you store the audio recordings?*
  **A:** No—the temp audio file is deleted in a `finally:` block immediately after transcription.

---

## 3. Multilingual (`English`, `Hindi`, `Marathi`)

### What It Does
Because our fine-tuned DistilBERT classifier is English-only, Devanagari messages in a customer-selected **Hindi** (`hi`) or **Marathi** (`mr`) chat are translated locally to English using `Helsinki-NLP/opus-mt-hi-en` and `Helsinki-NLP/opus-mt-mr-en` (both **Apache-2.0** licensed). Translated messages are **never** `auto`-routed—they go to `question` (for confirmation) or `human`, while `red` always stays `red`. Roman-script Hinglish stays with the existing Hinglish guard.

```mermaid
flowchart TD
  IN["Devanagari Message + Chosen Language (hi / mr)"] --> DIG["Convert Devanagari Digits ०-९ -> 0-9"]
  DIG --> MSK["Mask Secrets (****)"]
  MSK --> R1{"Hindi/Marathi Red Word on ORIGINAL?"}
  R1 -- Yes --> RED["RED: Fraud & Security + Hand-Written Reply"]
  R1 -- No --> TR{"Multilingual ON & Translation Succeeds?"}
  TR -- No --> HUM["HUMAN: Fallback Hand-Written Reply"]
  TR -- Yes --> EN["Translate Locally (opus-mt-hi-en / opus-mt-mr-en)"]
  EN --> R2{"Red Word on Translation?"}
  R2 -- Yes --> RED
  R2 -- No --> CLS["DistilBERT Classify -> Never Auto (Question or Human)"]
```

### Files & Functions
- [`backend/translate.py`](backend/translate.py) (`normalize_devanagari_digits`, `has_multilingual_red_word`, `translate_to_english`, `HINDI_RED_WORDS`, `MARATHI_RED_WORDS`)
- [`backend/multilingual_copy.py`](backend/multilingual_copy.py) (`MULTILINGUAL_COPY`, `get_lang_text` — hand-written replies/buttons in EN/HI/MR)
- [`backend/multilingual_pipeline.py`](backend/multilingual_pipeline.py) (`route_multilingual_message`)
- [`backend/pipeline.py`](backend/pipeline.py) (`route_message_core`) & [`backend/schemas.py`](backend/schemas.py)
- [`frontend/src/components/AgentDeskView.jsx`](frontend/src/components/AgentDeskView.jsx) (shows both original message and English translation)
- [`testing/multilingual.csv`](testing/multilingual.csv) & [`model_training/evaluate_multilingual.py`](model_training/evaluate_multilingual.py)

### How to Demo (Real Observed Outputs)
- **Hindi transfer query:** `"मैंने पैसे भेजे थे लेकिन अभी तक नहीं पहुंचे"` → translated locally to `"I sent money but haven't yet arrived"` (`7447.3 ms` cold load) → routed to `question` (never `auto`) with Hindi confirmation buttons.
- **Marathi transfer query:** `"मी पाठवलेले पैसे अजून पोहोचले नाहीत"` → translated locally to `"I had no money to take her home."` (`1536.3 ms` cold load) → because `auto` is blocked on translations, it safely asks for confirmation or routes to `human` instead of guessing wrong.
- **Theft in Hindi/Marathi:** `"मेरा फोन चोरी हो गया"` or `"माझे कार्ड हरवले आहे"` → matched on **original** text before translation → `red` (`Fraud and security`) even if translation is off or fails.

### Measured Speed & Limits
- **Tests:** `5/5` backend tests in [`test_multilingual.py`](backend/learning/tests/test_multilingual.py) pass.
- **Model licenses:** `Helsinki-NLP/opus-mt-hi-en` (`apache-2.0`), `Helsinki-NLP/opus-mt-mr-en` (`apache-2.0`), saved locally as `safetensors` in `backend/translation_models/`.
- **Limits:** `backend/model/` (DistilBERT weights) is not present on this machine, so end-to-end classification accuracy on [`testing/multilingual.csv`](testing/multilingual.csv) must be measured on the laptop holding `backend/model/`. Roman-script Hinglish is handled by the Hinglish guard, not translated.

### Judge Q&A
- **Q:** *Why block `auto` on translated messages?*
  **A:** As we observed directly with `opus-mt-mr-en` (`"मी पाठवलेले पैसे अजून पोहोचले नाहीत"` → `"I had no money to take her home."`), machine translation can distort banking phrasing—requiring `question` or `human` prevents silent misrouting.
- **Q:** *What if a customer types `"माझे कार्ड हरवले"` while translation is turned off?*
  **A:** Original-text red-word matching runs *before* translation, so theft/fraud still routes to `red` (`Fraud and security`).
