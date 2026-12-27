from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.project import Project
from app.models.part import Part
from app.models.order_request import OrderRequest

router = APIRouter()

Kind = Literal["part", "tool", "laser", "other"]
Status = Literal["pending", "approved", "ordered", "received", "rejected"]


def is_manager(u: User) -> bool:
    return u.role in (UserRole.ADMIN, UserRole.ENGINEER)


def _user_name(u: Optional[User]) -> str:
    if not u:
        return ""
    return f"{u.first_name or ''} {u.last_name or ''}".strip() or u.name or u.email


def to_dict(o: OrderRequest) -> dict:
    return {
        "id": o.id,
        "itemName": o.item_name,
        "kind": o.kind,
        "quantity": o.quantity,
        "cut": o.cut or 0,
        "unit": o.unit,
        "partId": o.part_id,
        "partCode": o.part.code if o.part else None,
        "supplier": (o.part.purchase_supplier or "") if o.part else "",
        "projectId": o.project_id,
        "projectCode": o.project.code if o.project else None,
        "notes": o.notes or "",
        "status": o.status,
        "responseNote": o.response_note or "",
        "requestedById": o.requested_by_id,
        "requestedBy": _user_name(o.requested_by),
        "handledBy": _user_name(o.handled_by),
        "createdAt": o.created_at.isoformat() if o.created_at else None,
        "updatedAt": o.updated_at.isoformat() if o.updated_at else None,
    }


class OrderIn(BaseModel):
    itemName: str = Field(min_length=1, max_length=300)
    kind: Kind = "part"
    quantity: int = Field(default=1, ge=1, le=100000)
    unit: str = Field(default="buc", max_length=20)
    partId: Optional[str] = None
    projectId: Optional[str] = None
    notes: str = ""


class StatusIn(BaseModel):
    status: Status
    responseNote: Optional[str] = None


def _get(db: Session, order_id: str) -> OrderRequest:
    o = db.query(OrderRequest).filter(OrderRequest.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Cererea nu există")
    return o


@router.get("")
def list_orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Managers see every request; everyone else sees only their own."""
    q = db.query(OrderRequest)
    if not is_manager(user):
        q = q.filter(OrderRequest.requested_by_id == user.id)
    return [to_dict(o) for o in q.order_by(OrderRequest.created_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_order(body: OrderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.projectId and not db.query(Project.id).filter(Project.id == body.projectId).first():
        raise HTTPException(status_code=400, detail="Proiectul nu există")
    if body.partId and not db.query(Part.id).filter(Part.id == body.partId).first():
        raise HTTPException(status_code=400, detail="Piesa nu există")
    if body.kind == "laser" and not body.partId:
        raise HTTPException(status_code=400, detail="Pentru tăiere laser alege piesa din catalog")
    o = OrderRequest(
        item_name=body.itemName.strip(),
        kind=body.kind,
        quantity=body.quantity,
        unit=body.unit.strip() or "buc",
        part_id=body.partId or None,
        project_id=body.projectId or None,
        notes=body.notes,
        requested_by_id=user.id,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return to_dict(o)


@router.patch("/{order_id}/status")
def set_status(order_id: str, body: StatusIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not is_manager(user):
        raise HTTPException(status_code=403, detail="Doar adminul sau inginerul pot schimba statusul")
    o = _get(db, order_id)
    o.status = body.status
    if body.responseNote is not None:
        o.response_note = body.responseNote
    o.handled_by_id = user.id
    db.commit()
    db.refresh(o)
    return to_dict(o)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    o = _get(db, order_id)
    own_pending = o.requested_by_id == user.id and o.status == "pending"
    if not (own_pending or user.role == UserRole.ADMIN):
        raise HTTPException(status_code=403, detail="Poți șterge doar cererile tale aflate în așteptare")
    db.delete(o)
    db.commit()
