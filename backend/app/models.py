import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, Float
from sqlalchemy.dialects.postgresql import UUID

from .database import Base


def gen_uuid():
    return str(uuid.uuid4())


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(String(36), primary_key=True, default=gen_uuid)

    # 1. Origin & customer
    complaint_source = Column(String(120))
    customer_name = Column(String(200))

    # 2. Product & batch identification
    product_name = Column(String(200))
    product_strength = Column(String(120))
    batch_number = Column(String(120))
    manufacturing_date = Column(String(20))
    expiry_date = Column(String(20))
    quantity_affected = Column(String(50))

    # 3. Complaint details
    complaint_type = Column(String(120))
    complaint_date = Column(String(20))
    description = Column(Text)

    # 4. Initial assessment & priority
    initial_severity = Column(String(50))
    priority = Column(String(50))

    # AI-derived
    risk_classification = Column(String(50))
    risk_rationale = Column(Text)
    suggested_next_action = Column(String(200))
    ai_summary = Column(Text)
    completeness_score = Column(Float, default=0.0)
    missing_fields = Column(Text)  # comma-separated
    duplicate_of = Column(String(36), nullable=True)
    capa_recommendation = Column(Text)

    status = Column(String(30), default="Pending Triage")
    raw_source_text = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)