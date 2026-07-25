from typing import Optional
from pydantic import BaseModel


class ExtractRequest(BaseModel):
    text: str


class ExtractedFields(BaseModel):
    complaint_source: Optional[str] = None
    customer_name: Optional[str] = None
    product_name: Optional[str] = None
    product_strength: Optional[str] = None
    batch_number: Optional[str] = None
    manufacturing_date: Optional[str] = None
    expiry_date: Optional[str] = None
    quantity_affected: Optional[str] = None
    complaint_type: Optional[str] = None
    complaint_date: Optional[str] = None
    description: Optional[str] = None
    initial_severity: Optional[str] = None
    priority: Optional[str] = None
    risk_classification: Optional[str] = None
    risk_rationale: Optional[str] = None
    suggested_next_action: Optional[str] = None
    ai_summary: Optional[str] = None
    completeness_score: Optional[float] = None
    missing_fields: Optional[str] = None
    capa_recommendation: Optional[str] = None


class ComplaintCreate(ExtractedFields):
    raw_source_text: Optional[str] = None


class ComplaintOut(ComplaintCreate):
    id: str
    status: str

    class Config:
        from_attributes = True


class AgentMessageRequest(BaseModel):
    message: str
    existing_fields: Optional[dict] = None


class ChatRequest(BaseModel):
    complaint_id: Optional[str] = None
    message: str