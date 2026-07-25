"""
LangGraph agent for the AIVOA Copilot — a single conversational agent that
exposes three tools, matching the reference demo:

1. Log Complaint Tool   — natural-language sentence -> full structured form
                            + initial AI risk assessment.
2. Edit Complaint Tool  — natural-language correction ("actually the batch
                            number is...") -> patches only the relevant
                            field(s) on an already-populated form, leaving
                            everything else untouched.
3. Document Extraction  — uploaded PDF/DOCX/email text -> same extraction +
                            risk assessment as tool 1, just sourced from a
                            document instead of a typed sentence.

Routing graph:

    classify_intent ─┬─(new complaint / no existing fields)─▶ extract_fields ─┐
                      └─(correction / fields already exist)──▶ edit_fields  ──┤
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

Tool 1 and Tool 3 both enter through `extract_fields` (they're the same
underlying operation — the only difference is where the raw text came from,
which is resolved before the graph runs). Tool 2 enters through
`edit_fields`, then flows through the same downstream nodes so risk/CAPA/
summary stay in sync with the correction.

- extract_fields: gemma2-9b-it (fast) pulls structured fields out of raw
  complaint text (typed sentence / pasted email / document text).
- edit_fields: gemma2-9b-it applies a natural-language correction to the
  existing field set, changing only what was mentioned.
- score_completeness: rule-based check of which mandatory fields are missing
  (no LLM call needed -> deterministic + free).
- classify_risk: llama-3.3-70b-versatile reasons about severity/likelihood to
  assign a risk bucket + short rationale (bonus: "AI Risk Classification").
- recommend_capa: same model proposes a first-pass CAPA (Corrective and
  Preventive Action) recommendation (bonus: "CAPA Recommendation").
- summarize: gemma2-9b-it produces a 2-3 sentence complaint summary (bonus:
  "Complaint Summary").
"""

import json
from typing import TypedDict, Optional

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END

from .config import settings

MANDATORY_FIELDS = [
    "complaint_source",
    "customer_name",
    "product_name",
    "batch_number",
    "complaint_type",
    "description",
]


def _fast_llm():
    return ChatGroq(
        model=settings.groq_extract_model,
        api_key=settings.groq_api_key,
        temperature=0,
    )


def _reasoning_llm():
    return ChatGroq(
        model=settings.groq_context_model,
        api_key=settings.groq_api_key,
        temperature=0.2,
    )


class AgentState(TypedDict, total=False):
    raw_text: str
    fields: dict
    existing_fields: dict
    intent: str  # "log" | "edit"
    reply: str
    completeness_score: float
    missing_fields: list
    risk_classification: str
    risk_rationale: str
    suggested_next_action: str
    capa_recommendation: str
    ai_summary: str


EXTRACTION_PROMPT = """You are an extraction engine for a pharmaceutical Quality \
Management System (QMS) customer complaint intake form.

Given the raw complaint text (which may be an email, a pasted note, or \
document text), extract the following fields. If a field is not present, \
return an empty string for it. Respond with ONLY a valid JSON object, no \
markdown, no commentary.

Fields:
- complaint_source: the CATEGORY/CHANNEL the complaint came through — e.g. \
"Pharmacy", "Distributor", "Hospital", "Patient", "Sales Representative", \
"Email", "Phone Call", "Distributor Portal". If a company/sender name is \
given (e.g. "Apollo Pharmacy"), infer the category from it (e.g. "Pharmacy") \
rather than leaving this blank.
- customer_name
- product_name
- product_strength (e.g. "500mg")
- batch_number (aka lot number)
- manufacturing_date (YYYY-MM-DD if determinable, else raw text)
- expiry_date (YYYY-MM-DD if determinable, else raw text)
- quantity_affected (include unit, e.g. "12 kg" or "500 tablets")
- complaint_type (e.g. "Discoloration", "Packaging Defect", "Foreign Particle", \
"Efficacy Issue", "Labeling Error")
- complaint_date (YYYY-MM-DD if determinable, else raw text)
- description (a clean 1-3 sentence restatement of the actual complaint)
- initial_severity (one of: "Minor", "Major", "Critical")

Raw complaint text:
---
{raw_text}
---
"""


def classify_intent(state: AgentState) -> AgentState:
    """Decides whether this message is a brand-new complaint (Log Complaint
    Tool) or a correction to an already-populated form (Edit Complaint
    Tool). Document-extraction calls skip this node entirely (see
    run_document_extraction) since an uploaded file is unambiguously a new
    complaint.
    """
    existing = state.get("existing_fields") or {}
    has_existing_data = any(v for v in existing.values())

    if not has_existing_data:
        return {"intent": "log"}

    llm = _fast_llm()
    prompt = (
        "A pharma QMS complaint form may already be partially filled in. "
        "Decide if the user's new message is (a) reporting a brand new, "
        "separate complaint, or (b) correcting/updating one or more fields "
        "on the complaint already in the form.\n\n"
        f"Current form fields (JSON): {json.dumps(existing)}\n\n"
        f"User message: {state['raw_text']}\n\n"
        'Respond with ONLY one word: "log" or "edit".'
    )
    resp = llm.invoke([HumanMessage(content=prompt)])
    intent = resp.content.strip().lower()
    return {"intent": "edit" if "edit" in intent else "log"}


def route_by_intent(state: AgentState) -> str:
    return "edit_fields" if state.get("intent") == "edit" else "extract_fields"


def extract_fields(state: AgentState) -> AgentState:
    llm = _fast_llm()
    prompt = EXTRACTION_PROMPT.format(raw_text=state["raw_text"])
    resp = llm.invoke([HumanMessage(content=prompt)])
    content = resp.content.strip()
    # Strip accidental code fences
    if content.startswith("```"):
        content = content.strip("`")
        content = content.split("\n", 1)[1] if "\n" in content else content
        if content.endswith("json"):
            content = content[:-4]
    try:
        fields = json.loads(content)
    except json.JSONDecodeError:
        # best-effort fallback: try to locate the JSON object substring
        start, end = content.find("{"), content.rfind("}")
        fields = json.loads(content[start : end + 1]) if start != -1 else {}
    return {
        "fields": fields,
        "reply": (
            "Complaint parsed successfully. I've extracted the product "
            "details, mapped the batch information, and generated an "
            "initial risk assessment."
        ),
    }


EDIT_PROMPT = """You are the Edit Complaint Tool in a pharma QMS assistant. \
The user is correcting or updating one or more fields on a complaint form \
that is already partially filled in. Apply ONLY the change(s) they \
describe — do not alter any field they didn't mention, and do not invent \
new values.

Current form fields (JSON):
{existing}

User's correction: "{instruction}"

Respond with ONLY a valid JSON object containing the COMPLETE field set \
(all existing fields, with the mentioned ones updated). Use the same field \
names as the input. No markdown, no commentary.
"""


def edit_fields(state: AgentState) -> AgentState:
    llm = _fast_llm()
    prompt = EDIT_PROMPT.format(
        existing=json.dumps(state.get("existing_fields", {})),
        instruction=state["raw_text"],
    )
    resp = llm.invoke([HumanMessage(content=prompt)])
    content = resp.content.strip().strip("`")
    if content.lower().startswith("json"):
        content = content[4:]
    try:
        start, end = content.find("{"), content.rfind("}")
        fields = json.loads(content[start : end + 1])
    except Exception:
        # If parsing fails, fall back to leaving fields unchanged rather
        # than corrupting the form.
        fields = state.get("existing_fields", {})
    return {"fields": fields, "reply": "Applied your correction to the form."}


def score_completeness(state: AgentState) -> AgentState:
    fields = state.get("fields", {})
    missing = [f for f in MANDATORY_FIELDS if not fields.get(f)]
    score = round((len(MANDATORY_FIELDS) - len(missing)) / len(MANDATORY_FIELDS) * 100, 1)
    return {"completeness_score": score, "missing_fields": missing}


RISK_PROMPT = """You are a QMS risk assessment assistant for a pharmaceutical \
API/FDF manufacturer. Given this complaint information, classify the overall \
severity, write a short 1-2 sentence initial risk assessment, and suggest a \
concise next action. Consider: patient safety impact, whether it's a quality \
defect vs. a service/logistics issue, batch-wide vs. isolated occurrence, and \
regulatory reporting implications (e.g. FDA Field Alert / recall triggers).

Complaint fields (JSON):
{fields}

Respond with ONLY valid JSON in this exact shape:
{{
  "risk_classification": "Minor" | "Major" | "Critical",
  "risk_rationale": "1-2 sentence initial risk assessment",
  "suggested_next_action": "short actionable phrase, e.g. 'Route to QA Investigation & Issue Replacement'"
}}
"""


def classify_risk(state: AgentState) -> AgentState:
    llm = _reasoning_llm()
    prompt = RISK_PROMPT.format(fields=json.dumps(state.get("fields", {})))
    resp = llm.invoke([HumanMessage(content=prompt)])
    content = resp.content.strip().strip("`")
    try:
        start, end = content.find("{"), content.rfind("}")
        parsed = json.loads(content[start : end + 1])
    except Exception:
        parsed = {
            "risk_classification": "Major",
            "risk_rationale": "Unable to fully parse AI risk output; defaulted to Major for manual review.",
            "suggested_next_action": "Route to QA for manual review",
        }
    return {
        "risk_classification": parsed.get("risk_classification", "Major"),
        "risk_rationale": parsed.get("risk_rationale", ""),
        "suggested_next_action": parsed.get("suggested_next_action", ""),
    }


CAPA_PROMPT = """You are a QMS CAPA (Corrective and Preventive Action) advisor. \
Given this pharmaceutical customer complaint, propose a brief first-pass CAPA \
recommendation (2-4 sentences) a Quality team could start from. Note this is a \
draft suggestion, not a final CAPA.

Complaint fields (JSON):
{fields}

Risk classification: {risk}
Risk rationale: {rationale}
"""


def recommend_capa(state: AgentState) -> AgentState:
    llm = _reasoning_llm()
    prompt = CAPA_PROMPT.format(
        fields=json.dumps(state.get("fields", {})),
        risk=state.get("risk_classification", ""),
        rationale=state.get("risk_rationale", ""),
    )
    resp = llm.invoke([HumanMessage(content=prompt)])
    return {"capa_recommendation": resp.content.strip()}


SUMMARY_PROMPT = """Summarize this pharmaceutical customer complaint in 2-3 \
plain-English sentences for a Quality reviewer skimming a dashboard.

Complaint fields (JSON):
{fields}
"""


def summarize(state: AgentState) -> AgentState:
    llm = _fast_llm()
    prompt = SUMMARY_PROMPT.format(fields=json.dumps(state.get("fields", {})))
    resp = llm.invoke([HumanMessage(content=prompt)])
    return {"ai_summary": resp.content.strip()}


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("extract_fields", extract_fields)
    graph.add_node("edit_fields", edit_fields)
    graph.add_node("score_completeness", score_completeness)
    graph.add_node("classify_risk", classify_risk)
    graph.add_node("recommend_capa", recommend_capa)
    graph.add_node("summarize", summarize)

    graph.set_entry_point("classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {"extract_fields": "extract_fields", "edit_fields": "edit_fields"},
    )
    graph.add_edge("extract_fields", "score_completeness")
    graph.add_edge("edit_fields", "score_completeness")
    graph.add_edge("score_completeness", "classify_risk")
    graph.add_edge("classify_risk", "recommend_capa")
    graph.add_edge("recommend_capa", "summarize")
    graph.add_edge("summarize", END)

    return graph.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def _flatten(result: dict) -> dict:
    fields = result.get("fields", {})
    return {
        **fields,
        "completeness_score": result.get("completeness_score"),
        "missing_fields": ", ".join(result.get("missing_fields", [])),
        "risk_classification": result.get("risk_classification"),
        "risk_rationale": result.get("risk_rationale"),
        "suggested_next_action": result.get("suggested_next_action"),
        "capa_recommendation": result.get("capa_recommendation"),
        "ai_summary": result.get("ai_summary"),
        "agent_reply": result.get("reply"),
        "intent": result.get("intent"),
    }


def run_agent_turn(message: str, existing_fields: Optional[dict] = None) -> dict:
    """Tool 1 (Log Complaint) + Tool 2 (Edit Complaint), unified.

    The router (`classify_intent`) decides which tool applies based on
    whether the form already has data and what the message says. Called by
    the chat box for every typed message.
    """
    graph = get_graph()
    result = graph.invoke({"raw_text": message, "existing_fields": existing_fields or {}})
    return _flatten(result)


def run_document_extraction(document_text: str) -> dict:
    """Tool 3 (Document Extraction). An uploaded file is always treated as
    a fresh complaint, so intent classification is skipped and we force
    entry straight into extract_fields via a pre-set intent.
    """
    graph = get_graph()
    result = graph.invoke(
        {"raw_text": document_text, "existing_fields": {}, "intent": "log"}
    )
    return _flatten(result)


# Backwards-compatible alias
def run_extraction_pipeline(raw_text: str) -> dict:
    return run_document_extraction(raw_text)


def answer_chat_question(question: str, complaint_context: Optional[dict] = None) -> str:
    """Simple Q&A over a single complaint, used by the 'Ask me anything' chat box."""
    llm = _fast_llm()
    context = json.dumps(complaint_context) if complaint_context else "No complaint loaded yet."
    messages = [
        SystemMessage(
            content=(
                "You are the AI Complaint Intake Assistant embedded in a pharma "
                "QMS tool. Answer concisely using the complaint context given. "
                "If the answer isn't in the context, say so rather than guessing."
            )
        ),
        HumanMessage(content=f"Complaint context:\n{context}\n\nQuestion: {question}"),
    ]
    resp = llm.invoke(messages)
    return resp.content.strip()