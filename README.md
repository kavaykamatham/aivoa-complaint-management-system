# AIVOA – AI-Powered Customer Complaint Management System

Round 1 Full Stack Developer Assessment submission.

An AI-assisted intake tool for pharmaceutical customer complaints (QMS-style):
type a complaint in plain English, paste an email, or upload a document —
the AIVOA Copilot extracts the structured fields, runs an AI risk
assessment, and populates the intake form directly (including the risk
assessment fields themselves, which live inside the form, not just the
chat panel). You can then correct any field with a natural-language
follow-up, and commit the finished complaint to the QMS ledger (database).

## Tech stack (per assignment spec)

| Layer            | Choice                                                   |
|-------------------|----------------------------------------------------------|
| Frontend          | React + Redux Toolkit (Vite)                              |
| Backend           | Python, FastAPI                                           |
| AI orchestration  | LangGraph                                                  |
| LLMs              | Groq — see model note below                                |
| Database          | PostgreSQL (MySQL also supported — see below)              |
| Font              | Google Inter                                               |

> **Model note:** the assignment brief names `gemma2-9b-it` and
> `llama-3.3-70b-versatile`. Both have since been deprecated by Groq. This
> project uses their current recommended replacements, `openai/gpt-oss-20b`
> (fast extraction/summary) and `openai/gpt-oss-120b` (risk/CAPA
> reasoning). Configurable via `GROQ_EXTRACT_MODEL` / `GROQ_CONTEXT_MODEL`
> in `.env` — check https://console.groq.com/docs/models if Groq rotates
> models again before you run this.

## Architecture

```
┌────────────────────┐        REST (/api)        ┌─────────────────────────┐
│  React + Redux SPA   │ ─────────────────────────▶│        FastAPI           │
│  - Complaint form     │                            │  /agent/message          │
│    (incl. embedded    │◀───────────────────────── │  /extract/upload         │
│    AI risk box)        │      JSON responses       │  /complaints (CRUD-lite) │
│  - AIVOA Copilot panel │                           │  /chat                   │
│  - Complaint list      │                           └──────────┬───────────────┘
└────────────────────┘                                          │
                                                        ┌─────────▼──────────┐
                                                        │   LangGraph agent   │
                                                        │  (3 tools, 1 graph) │
                                                        └─────────┬──────────┘
                                                                  │
                                                           Groq API (LLMs)
                                                                  │
                                                        ┌──────────▼──────────┐
                                                        │  Postgres/MySQL DB   │
                                                        └─────────────────────┘
```

### LangGraph agent — three tools (`backend/app/langgraph_agent.py`)

The AIVOA Copilot is one conversational agent exposing three tools, all
implemented as a single LangGraph with a routing entry point:

```
                     ┌─(no data yet / new complaint)──▶ extract_fields ─┐
classify_intent ─────┤                                                  │
                     └─(fields exist / correction)────▶ edit_fields ────┤
                                                                         ▼
                                                          score_completeness
                                                                         │
                                                                         ▼
                                                                 classify_risk
                                                                         │
                                                                         ▼
                                                                recommend_capa
                                                                         │
                                                                         ▼
                                                                    summarize
                                                                         │
                                                                         ▼
                                                                        END
```

1. **Log Complaint Tool** (`extract_fields`) — turns a typed sentence,
   pasted email, or document text into the structured JSON matching the
   intake form, in one shot. Also returns a natural confirmation message
   ("Complaint parsed successfully. I've extracted the product details,
   mapped the batch information, and generated an initial risk
   assessment.") shown in the chat panel.
2. **Edit Complaint Tool** (`edit_fields`) — given the form's current
   fields plus a plain-English correction ("actually the expiry date is
   April 2028"), returns the full field set with only the mentioned
   value(s) changed — everything else is passed through untouched.
3. **Document Extraction Tool** — same underlying `extract_fields` node,
   entered via `run_document_extraction()`, which skips intent
   classification since an uploaded file is unambiguously a new complaint.

`classify_intent` is the router: if the form has no data yet, it goes
straight to the Log tool; if fields already exist, a lightweight LLM call
decides whether the new message is a fresh complaint or a correction to the
one on screen, and routes to Log or Edit accordingly.

Both branches then flow through the same shared tail so the risk
assessment stays consistent no matter which tool populated the fields:

- **`score_completeness`** — deterministic, rule-based check of which
  mandatory fields (source, customer, product, batch, type, description)
  are missing. No LLM call. *(Bonus: Complaint Completeness Checker)*
- **`classify_risk`** — reasons over the fields (patient-safety impact,
  batch-wide vs. isolated, etc.) and returns three things that populate the
  **"AI copilot risk assessment"** box directly inside the intake form:
  **Severity** (`Minor` / `Major` / `Critical`), **Suggested Next Action**
  (a short actionable phrase, e.g. "Route to QA Investigation & Issue
  Replacement"), and **Initial Risk Assessment** (a 1-2 sentence
  rationale). *(Bonus: AI Risk Classification)*
- **`recommend_capa`** — separately drafts a longer, more detailed
  first-pass CAPA recommendation, shown in the AIVOA Copilot side panel as
  an additional bonus feature beyond the core Suggested Next Action.
  *(Bonus: CAPA Recommendation)*
- **`summarize`** — produces a short summary for the dashboard. *(Bonus:
  Complaint Summary)*

**Duplicate Complaint Detection** *(bonus)* is implemented at the API layer
(`main.py`) rather than in the graph: on save, it compares the new
complaint's description against existing complaints sharing the same
product + batch using string similarity — this needs the DB, so it happens
after the graph runs, at persistence time.

The **"Ask me anything about this complaint"** box is a separate, read-only
Q&A call (`answer_chat_question`) — intentionally *not* wired into the
Log/Edit router, so idle questions can never accidentally mutate the form.

## Project layout

```
aivoa-complaint-system/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI routes
│   │   ├── langgraph_agent.py LangGraph agent (3 tools) + Groq calls
│   │   ├── models.py          SQLAlchemy Complaint model
│   │   ├── schemas.py         Pydantic request/response models
│   │   ├── database.py        DB session/engine
│   │   └── config.py          Env-driven settings
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ComplaintForm.jsx       intake form + embedded AI risk box
│   │   │   ├── AIAssistantPanel.jsx    chat (Log/Edit tools), upload (Document tool), Q&A
│   │   │   └── ComplaintList.jsx       saved-complaints table
│   │   ├── store/                      Redux Toolkit slice + store
│   │   ├── api/client.js               axios wrapper
│   │   └── App.jsx
│   ├── index.html
│   └── package.json
└── sample-data/
    ├── sample_complaint_1.txt   discoloration, higher risk
    └── sample_complaint_2.txt   packaging defect, lower risk
```

## Setup

### 1. Database

Create a Postgres database (or MySQL — swap the SQLAlchemy URL and driver,
e.g. `mysql+pymysql://user:pass@host/db` with `pymysql` installed):

```bash
createdb complaints
```

### 2. Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
# edit .env: set DATABASE_URL and GROQ_API_KEY
#   get a free Groq API key at https://console.groq.com
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/api/health` — it should return
`{"status":"ok","groq_api_key_configured":true}`. If
`groq_api_key_configured` is `false`, your `.env` isn't being picked up —
double check it's named exactly `.env` (not `.env.txt`) and sits directly
inside `backend/`.

Tables are auto-created on first run via `Base.metadata.create_all`. If you
pull a version of this repo where `models.py` changed (new columns), drop
and let the table recreate rather than trying to migrate manually — there's
no real data to preserve during development.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:5173`. The dev server proxies `/api` to
`http://localhost:8000`.

### 4. Try it

Try all three tools, in order:

1. **Log Complaint Tool** — type something like: *"Apollo Pharmacy reported
   discolored capsules in Amoxicillin Capsules 500mg, batch AMX240602,
   manufactured March 2026, expiring February 2028."* into the chat box.
   The form populates, the badge changes to **"● Ready to Commit"**, and
   the **AI copilot risk assessment** box (inside the form) fills in with
   Severity, Suggested Next Action, and Initial Risk Assessment.
2. **Edit Complaint Tool** — once the form has data, type a correction like
   *"actually the expiry date is April 2028"* — only that field updates,
   everything else (including the risk assessment) stays as-is unless the
   correction changes something risk-relevant.
3. **Document Extraction Tool** — drag `sample-data/sample_complaint_1.txt`
   (or `sample_complaint_2.txt`) onto the dropzone; the whole form and risk
   assessment populate from the document.

Then try the separate "Ask me anything about this complaint" box for
read-only questions like "what's the batch number?" or "is this urgent?"
without risking a field getting changed by accident.

Finally, click **"Commit to QMS Ledger"** to save — it'll appear in the
"Logged Complaints" table at the bottom of the page.

## Notes on scope

- Production-grade OCR/document parsing was explicitly marked **not
  required** by the assignment — file upload extraction here does plain
  text extraction from `.txt`/`.pdf`/`.docx`/`.eml` and hands the raw text
  to the LLM extraction step, which is sufficient for the demo.
- CORS is wide open (`allow_origins=["*"]`) for local dev simplicity; would
  be locked down for a real deployment.
- Duplicate detection is intentionally simple (string similarity within
  same product+batch) — a production version would likely use embeddings.
- Form draft state lives in Redux (browser memory) until "Commit to QMS
  Ledger" is clicked, at which point it's persisted to Postgres — refreshing
  before committing loses the draft, same as any unsaved web form.

## What's still on you

- Watch the demo video and tweak the workflow/UI copy to match it exactly
  where it diverges from this scaffold.
- Generate/collect your own sample complaint documents (PDF/email/image) —
  a couple of `.txt` samples are included as a starting point.
- Record the 10–15 min demo video walking through the AI tools, frontend
  workflow, code/architecture, and LangGraph implementation.
- Be ready to explain and extend the implementation live in the interview.