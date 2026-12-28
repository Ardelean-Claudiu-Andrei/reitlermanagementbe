import uuid
from sqlalchemy import Column, String, DateTime, Date, Text, Integer, Boolean, JSON
from sqlalchemy.sql import func
from app.database import Base


class Car(Base):
    __tablename__ = "cars"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    plate_number = Column(String(20), nullable=False, unique=True)
    brand = Column(String(100), default="")
    model = Column(String(100), default="")
    year = Column(Integer, nullable=True)
    vin = Column(String(50), default="")
    seats = Column(Integer, nullable=False)
    is_company_owned = Column(Boolean, nullable=False, default=True)
    owner_name = Column(String(200), default="")
    driver = Column(String(200), default="")

    rca_start = Column(Date, nullable=True)
    rca_expiry = Column(Date, nullable=True)
    casco_start = Column(Date, nullable=True)
    casco_expiry = Column(Date, nullable=True)
    itp_start = Column(Date, nullable=True)
    itp_expiry = Column(Date, nullable=True)
    # [{"country": "RO", "startDate": "2026-01-01" | null, "expiryDate": "2027-01-01"}]
    vignettes = Column(JSON, nullable=True)
    service_due = Column(Date, nullable=True)

    has_first_aid_kit = Column(Boolean, nullable=False, default=False)
    first_aid_kit_expiry = Column(Date, nullable=True)
    has_extinguisher = Column(Boolean, nullable=False, default=False)
    extinguisher_expiry = Column(Date, nullable=True)
    triangles_count = Column(Integer, nullable=False, default=0)
    vests_count = Column(Integer, nullable=False, default=0)

    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
