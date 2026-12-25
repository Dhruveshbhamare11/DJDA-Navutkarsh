# IntentFit: Project Brief & API Contract

## 1. Goal
A fintech gets customer messages about payments, transfers, refunds and account access. Build a web app that routes each message to one of 77 intents (BANKING77) and says when a human should review it.

## 2. Organiser Rules
- Start from `distilbert/distilbert-base-uncased` (Apache-2.0) and fine-tune it ourselves.
- Data: `PolyAI/banking77` (CC BY 4.0). Make validation from the training split; never train or tune on test.
- Document split, preprocessing, training choices, and measured results.

## 3. Lanes & Desks
- **4 Lanes:** `red` (fraud/theft -> human first), `human`, `auto`, `question` (1 clarifying question).
- **8 Desks:** `Fraud and security`, `Top-ups`, `Transfers`, `Cash and ATM`, `Currency exchange`, `Card payments and refunds`, `Account and identity`, `Cards`.

## 4. API Contract
| Call | Send | Get |
|---|---|---|
| `POST /route` | `message`, optional `auto_threshold`, optional `customer_id` | route result (`lane`, `intent`, `desk`, `reply`, `options`, `helper_card`, `safe_mode`, `not_understood`, `protection`, `repeat`) |
| `POST /answer` | `message`, `intent` (77 intents, `desk:*`, or `none_of_these`), optional `customer_id` | route result |
| `GET /cases` | nothing | list of open/resolved Repeat-Contact cases |
| `POST /case/resolve` | `case_id` | updated case (`status="resolved"`) |
| `POST /case/split` | `case_id`, optional `message_index` | new split case (`"Not the same issue"`) |
| `POST /case/reset` | nothing | `{"status": "reset"}` |
| `POST /feedback` | `message`, `correct_intent` | `{"status": "saved"}` |
| `GET /intents` | nothing | list of `{intent, desk}` |
| `GET /rushhour` | nothing | list of replay rows |
| `GET /health` | nothing | `{mode, safe_mode, reason}` |
| `POST /safemode` | `{"on": bool}` | `{safe_mode, reason}` |
| `POST /protection` | `transaction_date`, `alert_date` | `{status, headline, deadline, days_left, rule, steps, disclaimer}` |
| `GET /rameshtest` | nothing | `{total, safe, unsafe, understood, sent_to_human, rows}` |
| `GET /rbichecklist` | nothing | `{title, disclaimer, items}` |
| `POST /why` | `message` | word-removal confidence drops (`503` in Safe Mode) |
| `POST /flip` | `original_message`, `edited_message` | side-by-side flip summary (`503` in Safe Mode) |

## 5. Rules
- Never invent scores or save unmasked messages. Limit messages to 500 characters.
- Run locally on `127.0.0.1` (no public link). Never promise a refund, time, or legal protection.
