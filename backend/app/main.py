from difflib import SequenceMatcher

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import models, schemas
from .config import settings
from .database import Base, engine, get_db
from .langgraph_agent import run_agent_turn, run_document_extraction, answer_chat_question

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AIVOA Complaint Management API")

if not settings.groq_api_key:
    print(
        "\n*** WARNING: GROQ_API_KEY is not set. AI features will fail with a "
        "500 error until you set it in backend/.env and restart uvicorn. ***\n"
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten for production
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_text_from_upload(file: UploadFile) -> str:
    """Lightweight text extraction. Production-grade OCR/parsing not required per spec."""
    content = file.file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".txt") or filename.endswith(".eml"):
        return content.decode(errors="ignore")

    if filename.endswith(".docx"):
        import docx  # python-docx must be installed if you use this path
        import io

        doc = docx.Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs)

    if filename.endswith(".pdf"):
        import pypdf
        import io

        reader = pypdf.PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    # Fallback: best-effort decode
    return content.decode(errors="ignore")


@app.get("/api/health")
def health():
    return {"status": "ok", "groq_api_key_configured": bool(settings.groq_api_key)}


@app.post("/api/agent/message")
def agent_message(payload: schemas.AgentMessageRequest):
    """Single chat entry point covering Tool 1 (Log Complaint) and Tool 2
    (Edit Complaint). The agent's `classify_intent` node decides which tool
    applies based on the message and whether the form already has data.
    """
    if not payload.message.strip():
        raise HTTPException(400, "message is empty")
    result = run_agent_turn(payload.message, payload.existing_fields)
    return result


@app.post("/api/extract", response_model=schemas.ExtractedFields)
def extract(payload: schemas.ExtractRequest):
    """Legacy alias for the Log Complaint tool on raw text."""
    if not payload.text.strip():
        raise HTTPException(400, "text is empty")
    return run_agent_turn(payload.text, {})


@app.post("/api/extract/upload")
def extract_from_file(file: UploadFile = File(...)):
    """Tool 3: Document Extraction — PDF/DOCX/TXT/EML -> full form + risk assessment."""
    text = _extract_text_from_upload(file)
    if not text.strip():
        raise HTTPException(400, "Could not extract any text from the uploaded file")
    result = run_document_extraction(text)
    return result


@app.post("/api/complaints", response_model=schemas.ComplaintOut)
def create_complaint(payload: schemas.ComplaintCreate, db: Session = Depends(get_db)):
    complaint = models.Complaint(**payload.model_dump())

    # Bonus: naive duplicate detection against recent complaints from same product/batch
    candidates = (
        db.query(models.Complaint)
        .filter(models.Complaint.product_name == payload.product_name)
        .filter(models.Complaint.batch_number == payload.batch_number)
        .all()
    )
    for c in candidates:
        similarity = SequenceMatcher(
            None, (c.description or ""), (payload.description or "")
        ).ratio()
        if similarity > 0.75:
            complaint.duplicate_of = c.id
            break

    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return complaint


@app.get("/api/complaints", response_model=list[schemas.ComplaintOut])
def list_complaints(db: Session = Depends(get_db)):
    return db.query(models.Complaint).order_by(models.Complaint.created_at.desc()).all()


@app.get("/api/complaints/{complaint_id}", response_model=schemas.ComplaintOut)
def get_complaint(complaint_id: str, db: Session = Depends(get_db)):
    complaint = db.get(models.Complaint, complaint_id)
    if not complaint:
        raise HTTPException(404, "Complaint not found")
    return complaint


@app.post("/api/chat")
def chat(payload: schemas.ChatRequest, db: Session = Depends(get_db)):
    context = None
    if payload.complaint_id:
        complaint = db.get(models.Complaint, payload.complaint_id)
        if complaint:
            context = schemas.ComplaintOut.model_validate(complaint).model_dump()
    answer = answer_chat_question(payload.message, context)
    return {"answer": answer}
