from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.models.car import Car

router = APIRouter()


class Vignette(BaseModel):
    country: str = Field(min_length=1, max_length=50)
    startDate: Optional[date] = None
    expiryDate: date

    @model_validator(mode="after")
    def check_range(self):
        if self.startDate and self.startDate > self.expiryDate:
            raise ValueError(f"Rovinieta {self.country}: data de început e după data expirării")
        return self


class CarIn(BaseModel):
    """Used for both create and update (PUT replaces the whole record)."""
    plateNumber: str = Field(min_length=1, max_length=20)
    brand: str = ""
    model: str = ""
    year: Optional[int] = None
    vin: str = ""
    seats: int = Field(ge=1, le=60)
    isCompanyOwned: bool = True
    ownerName: str = ""
    driver: str = ""
    rcaStart: Optional[date] = None
    rcaExpiry: Optional[date] = None
    cascoStart: Optional[date] = None
    cascoExpiry: Optional[date] = None
    itpStart: Optional[date] = None
    itpExpiry: Optional[date] = None
    vignettes: list[Vignette] = []
    serviceDue: Optional[date] = None
    hasFirstAidKit: bool = False
    firstAidKitExpiry: Optional[date] = None
    hasExtinguisher: bool = False
    extinguisherExpiry: Optional[date] = None
    trianglesCount: int = Field(default=0, ge=0)
    vestsCount: int = Field(default=0, ge=0)
    notes: str = ""

    @field_validator("plateNumber")
    @classmethod
    def normalize_plate(cls, v: str) -> str:
        v = " ".join(v.upper().split())
        if not v:
            raise ValueError("Numărul de înmatriculare este obligatoriu")
        return v

    @model_validator(mode="after")
    def check_ranges(self):
        for name, start, end in [("RCA", self.rcaStart, self.rcaExpiry),
                                 ("CASCO", self.cascoStart, self.cascoExpiry),
                                 ("ITP", self.itpStart, self.itpExpiry)]:
            if start and end and start > end:
                raise ValueError(f"{name}: data de început e după data expirării")
        return self

    @field_validator("vin")
    @classmethod
    def normalize_vin(cls, v: str) -> str:
        return v.strip().upper()


# camelCase API field -> snake_case column
FIELDS = {
    "plateNumber": "plate_number", "brand": "brand", "model": "model", "year": "year",
    "vin": "vin", "seats": "seats", "isCompanyOwned": "is_company_owned",
    "ownerName": "owner_name", "driver": "driver",
    "rcaStart": "rca_start", "rcaExpiry": "rca_expiry",
    "cascoStart": "casco_start", "cascoExpiry": "casco_expiry",
    "itpStart": "itp_start", "itpExpiry": "itp_expiry", "serviceDue": "service_due",
    "hasFirstAidKit": "has_first_aid_kit", "firstAidKitExpiry": "first_aid_kit_expiry",
    "hasExtinguisher": "has_extinguisher", "extinguisherExpiry": "extinguisher_expiry",
    "trianglesCount": "triangles_count", "vestsCount": "vests_count", "notes": "notes",
}


def car_to_dict(c: Car) -> dict:
    out = {"id": c.id}
    for api, col in FIELDS.items():
        v = getattr(c, col)
        out[api] = v.isoformat() if isinstance(v, date) else v
    out["notes"] = c.notes or ""
    out["vignettes"] = c.vignettes or []
    out["createdAt"] = c.created_at.isoformat() if c.created_at else None
    out["updatedAt"] = c.updated_at.isoformat() if c.updated_at else None
    return out


def apply(c: Car, body: CarIn) -> None:
    for api, col in FIELDS.items():
        setattr(c, col, getattr(body, api))
    c.vignettes = [v.model_dump(mode="json") for v in body.vignettes]


def commit_or_409(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Există deja o mașină cu acest număr de înmatriculare")


def get_or_404(db: Session, car_id: str) -> Car:
    c = db.query(Car).filter(Car.id == car_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Car not found")
    return c


@router.get("")
def list_cars(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return [car_to_dict(c) for c in db.query(Car).order_by(Car.plate_number).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_car(body: CarIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    c = Car()
    apply(c, body)
    db.add(c)
    commit_or_409(db)
    db.refresh(c)
    return car_to_dict(c)


@router.put("/{car_id}")
def update_car(car_id: str, body: CarIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    c = get_or_404(db, car_id)
    apply(c, body)
    commit_or_409(db)
    db.refresh(c)
    return car_to_dict(c)


@router.delete("/{car_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_car(car_id: str, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    db.delete(get_or_404(db, car_id))
    db.commit()
