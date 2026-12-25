# IntentFit — Visual System Architecture, Flows & Core Terms

This guide explains the **entire IntentFit system** using diagrams, step-by-step flows, and simple definitions for every technical term.

---

## 1. Big Picture: How the 4 Team Folders Connect

```mermaid
flowchart LR
    P1["Person 1: model_training/\nTrains DistilBERT & tunes qhat"] -->|"USB copy: model/ + metrics.json"| BE
    P1 -->|"rush_hour.csv"| BE
    P4["Person 4: testing/\nVerifies 77 intents & writes replies"] -->|"replies.json"| BE
    FE["Person 3: frontend/\nCustomer + Agent Web UI"] <-->|"HTTP JSON (localhost)"| BE["Person 2: backend/\nFastAPI + Uvicorn Server"]
    BE -->|"Saves masked rows"| CSV["corrections.csv"]
```

### Flow Explained Simply
1. **Person 1** trains the AI model offline and hands over the `model/` folder (by USB) plus `rush_hour.csv`.
2. **Person 4** writes safe, caring replies and 2-button clarifying questions in `testing/replies.json`.
3. **Person 2 (You)** runs the **FastAPI backend** that loads the model + `replies.json`, applies safety & routing rules, and exposes 6 API endpoints.
4. **Person 3** builds the **web UI** that sends customer messages to your backend and displays the result.

---

## 2. Live Message Flow (`POST /route` and `POST /answer`)

```mermaid
sequenceDiagram
    participant U as Customer / Judge
    participant FE as Frontend UI
    participant API as Backend (/route)
    participant SEC as Secret Hider
    participant AI as DistilBERT / Mock
    participant LANE as Desk & Lane Engine
    participant REP as replies.json

    U->>FE: Types message (e.g. "My card 4111222233334444 was stolen")
    FE->>API: POST /route { message, auto_threshold? }
    API->>SEC: Cut to 500 chars & replace card/PIN/OTP with ****
    SEC-->>API: Safe masked message
    API->>AI: Predict probabilities for all 77 intents
    AI-->>API: 77 probabilities + Top 3 + Shortlist
    API->>LANE: Map intents to 8 desks & pick lane (red/human/auto/question)
    LANE->>REP: Get caring reply (and 2 button labels if lane == question)
    REP-->>API: reply + options[]
    API-->>FE: Return { lane, intent, desk, reply, options, helper_card }
    FE-->>U: Shows reply (or 2 question buttons)

    opt If lane was "question" and customer clicks a button
        U->>FE: Clicks Option A or Option B
        FE->>API: POST /answer { message, intent }
        API->>SEC: Mask message again
        API->>REP: Get caring reply for chosen intent
        API-->>FE: Return final route result + helper_card
    end
```

### Step-by-Step Walkthrough
1. **Customer sends a message:** The UI calls `POST /route`.
2. **Safety check first:** Before any AI or logging runs, the **Secret Hider** trims the message to **500 characters** and replaces card numbers, PINs, and OTPs with `****`.
3. **AI scores 77 intents:** In `mock` mode, sample scores are returned. In `model` mode, DistilBERT outputs a probability (0.0 to 1.0) for each of the 77 banking intents.
4. **Desk & Lane Engine decides:** Using the probabilities, `qhat` shortlist, and red keywords, it picks one of 4 lanes (`red`, `human`, `auto`, or `question`).
5. **Reply lookup:** It fetches a pre-written caring reply from `testing/replies.json` (never promising a refund or exact time).
6. **If `question`:** The UI shows 2 buttons. When the customer clicks one, the UI calls `POST /answer` with the chosen `intent`, and the backend returns the final routed answer.

---

## 3. Inside the Decision Engine (Lane Rules Flowchart)

The backend checks these rules **in strict top-to-bottom order**:

```mermaid
flowchart TD
    Start["Masked Message + 77 Intent Probabilities"] --> C1{"Rule 1: Fraud desk prob >= 0.20\nOR red keyword found?"}
    C1 -->|"Yes"| L_RED["LANE: red\nUrgency: high -> Human reviews first"]
    C1 -->|"No"| C2{"Rule 2: Top intent prob < 0.30\nOR shortlist size > 5?"}
    C2 -->|"Yes"| L_HUM1["LANE: human\nModel is too unsure -> Human reviews"]
    C2 -->|"No"| C3{"Rule 3: Shortlist size <= 1\nOR desk confidence >= 0.90?"}
    C3 -->|"Yes"| L_AUTO["LANE: auto\nHigh confidence -> Auto-reply & route"]
    C3 -->|"No"| C4{"Rule 4: Shortlist size == 2 or 3?"}
    C4 -->|"Yes"| L_QUES["LANE: question\nAsk 1 simple question with 2 buttons"]
    C4 -->|"No"| L_HUM2["LANE: human\nEverything else -> Human reviews"]
```

### 8 Support Desks (First Matching Rule Wins)
When an intent is predicted, the backend assigns its **Desk** by checking the intent name in this order:
1. `lost_or_stolen`, `compromised`, `not_recognised`, `swallowed` -> **Fraud and security**
2. `top_up`, `topping` -> **Top-ups**
3. `transfer`, `beneficiary`, `receiving_money` -> **Transfers**
4. `cash`, `atm` -> **Cash and ATM**
5. `exchange`, `fiat` -> **Currency exchange**
6. `refund`, `charge`, `payment`, `direct_debit`, `transaction` -> **Card payments and refunds**
7. `identity`, `verify`, `passcode`, `pin`, `personal`, `terminate`, `age_limit`, `country`, `phone` -> **Account and identity**
8. Anything else -> **Cards**

---

## 4. Feedback & Rush Hour Flow (`POST /feedback` & `GET /rushhour`)

```mermaid
flowchart LR
    subgraph Feedback["Fool My Bot (POST /feedback)"]
        F1["Agent/Judge submits\nmessage + correct_intent"] --> F2["Secret Hider masks\ncard/PIN/OTP -> ****"]
        F2 --> F3["Append row to\nbackend/corrections.csv"]
        F3 --> F4["Return { status: saved }"]
    end

    subgraph RushHour["Rush Hour Replay (GET /rushhour)"]
        R1["Read Person 1's\nrush_hour.csv"] --> R2["Mask message"]
        R2 --> R3["Calculate Harm Score\nfor baseline & ours"]
        R3 --> R4["Return replay list\nto Frontend"]
    end
```

### Harm Score Points (Lower is Better)
```mermaid
flowchart TD
    H1{"True desk is Fraud\nAND not flagged red?"} -->|"Yes"| P10["10.0 pts (Worst: missed fraud)"]
    H1 -->|"No"| H2{"Lane == question\nAND true intent missing?"}
    H2 -->|"Yes"| P35["3.5 pts (Asked wrong options)"]
    H2 -->|"No"| H3{"Lane == auto\nAND wrong desk?"}
    H3 -->|"Yes"| P3["3.0 pts (Wrong auto-route)"]
    H3 -->|"No"| H4{"False red alert\nOR sent to human?"}
    H4 -->|"Yes"| P1["1.0 pt (Human review cost)"]
    H4 -->|"No"| H5{"Lane == question\nAND true intent in options?"}
    H5 -->|"Yes"| P05["0.5 pts (Quick clarification)"]
    H5 -->|"No"| P0["0.0 pts (Correct auto or red!)"]
```

---

## 5. Core Terms Explained Simply

| Term | Simple Meaning |
|---|---|
| **API Contract** | The agreed list of 6 URLs (`/route`, `/answer`, `/feedback`, `/intents`, `/rushhour`, `/health`), what inputs they accept, and what JSON they return. Nobody changes it without telling the whole team. |
| **JSON** | Lightweight text format (`{"key": "value"}`) used to send data between the frontend and backend. |
| **CORS** | A browser security setting. Enabling CORS in FastAPI lets Person 3's frontend page talk to your backend server on `localhost`. |
| **Secret Hider** | A function that finds card numbers, PINs, and OTPs in a message and replaces them with `****` so sensitive numbers are never saved or shown. |
| **500-char Limit** | Rejecting or trimming messages longer than 500 characters to keep requests fast and safe. |
| **Intent (BANKING77)** | One of 77 specific banking customer problems (for example: `lost_or_stolen_card`, `transfer_not_received_by_recipient`). |
| **Desk** | One of the 8 human support teams (like `Fraud and security` or `Transfers`) that handles a group of related intents. |
| **Desk Probability** | The total probability of all intents that belong to the same desk (for example, adding up all fraud-related intent probabilities). |
| **`qhat` & Shortlist** | `qhat` is a cutoff tuned by Person 1. Any intent with probability $\ge 1 - \hat{q}$ goes into the **shortlist** of likely answers. A shortlist of 1 means the model is very sure; 2–3 means it asks a question. |
| **Lane** | The routing decision: `red` (urgent fraud -> human first), `auto` (confident -> auto-reply), `question` (2–3 options -> ask customer), or `human` (unsure -> human agent). |
| **Red Keywords** | Words/phrases that trigger `red` lane immediately: `stolen`, `fraud`, `hacked`, `scam`, `someone used`, `didn't make`, `unauthorised`. |
| **`helper_card`** | A summary box sent to the support agent (`Neha`) showing the masked message, top 3 guesses, shortlist size, desk confidence, urgency (`high`/`normal`), and reason. |
| **`corrections.csv`** | A CSV file where `POST /feedback` saves masked messages alongside the `correct_intent` so mistakes can be reviewed later. |
| **Rush Hour & Harm Score** | A replay of many messages (`rush_hour.csv`) comparing a **baseline** model (auto-routes everything) against **ours** (uses lanes), scored by how much customer harm mistakes cause (lower is better). |
