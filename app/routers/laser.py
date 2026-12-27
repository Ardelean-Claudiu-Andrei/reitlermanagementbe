import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.part import Part
from app.models.project import Project
from app.models.order_request import OrderRequest
from app.models.production_step_definition import ProductionStepDefinition
from app.models.uploaded_file import UploadedFile
from app.routers.uploads import uploaded_file_to_dict
from app.services.laser_cutting_pdf_service import _collect_project_laser_parts

router = APIRouter()


class CutIn(BaseModel):
    cut: int = Field(ge=0)

ACTIVE_STATUSES = ("in-progress",)
# Files the laser operator needs; welding/bending drawings belong to later steps.
LASER_FILE_CATEGORIES = ("dxf", "pdf", "image")


def _user_name(u: User) -> str:
    return f"{u.first_name or ''} {u.last_name or ''}".strip() or u.name or u.email


def _files_by_part(part_ids: list[str], db: Session) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {pid: [] for pid in part_ids}
    if not part_ids:
        return out
    files = (
        db.query(UploadedFile)
        .filter(
            UploadedFile.entity_type == "part",
            UploadedFile.entity_id.in_(part_ids),
            UploadedFile.file_category.in_(LASER_FILE_CATEGORIES),
        )
        .order_by(UploadedFile.uploaded_at)
        .all()
    )
    for f in files:
        out[f.entity_id].append(uploaded_file_to_dict(f))
    return out


def _item(part: Part | None, part_id: str, name: str, qty: int, prog: dict, location: str, part_files: list[dict]) -> dict:
    cut = min(int(prog.get("cut", 0)), qty)
    return {
        "partId": part_id,
        "code": (part.code or "") if part else "",
        "name": name,
        "quantity": qty,
        "cut": cut,
        "done": cut >= qty,
        "cutBy": prog.get("by", "") or "",
        "cutAt": prog.get("at"),
        "location": location,
        "material": (part.material or "") if part else "",
        "thickness": part.thickness if part else None,
        "imageUrl": next((f["url"] for f in part_files if f["fileCategory"] == "image"), None),
        "files": [f for f in part_files if f["fileCategory"] != "image"],
    }


def _project_laser(p: Project, db: Session) -> dict:
    items = _collect_project_laser_parts(p, db)
    part_ids = [i["entity_id"] for i in items]
    parts = {pt.id: pt for pt in db.query(Part).filter(Part.id.in_(part_ids)).all()} if part_ids else {}
    files = _files_by_part(part_ids, db)
    progress = p.laser_progress or {}
    out_items = [
        _item(parts.get(i["entity_id"]), i["entity_id"], i["name"], i["quantity"],
              progress.get(i["entity_id"]) or {}, i["location"], files.get(i["entity_id"], []))
        for i in items
    ]
    return {
        "projectId": p.id,
        "code": p.code,
        "name": p.name,
        "status": p.status,
        "deadline": p.deadline or "",
        "company": p.company.name if p.company else "",
        "items": out_items,
    }


def _laser_step_keys(part: Part, db: Session) -> list[str]:
    """Production-step keys (same format as the project page) of this part's laser-cutting steps."""
    steps = part.production_steps or []
    def_ids = [s.get("definitionId") for s in steps if s.get("definitionId")]
    def_names = {
        d.id: d.name for d in db.query(ProductionStepDefinition).filter(ProductionStepDefinition.id.in_(def_ids)).all()
    } if def_ids else {}
    keys = []
    for s in steps:
        label = " ".join([s.get("name") or "", def_names.get(s.get("definitionId"), "")]).lower()
        if "laser" in label and s.get("id"):
            keys.append(f"part:{part.id}:step:{s['id']}")
    return keys


# ─── Laser-cut requests (from "Cereri comandă", kind = laser) ───────────────────

OPEN_REQUEST_STATUSES = ("pending", "approved", "ordered")


def _request_dict(o: OrderRequest, files: list[dict]) -> dict:
    part = o.part
    item = _item(
        part, o.part_id or "", part.name if part else o.item_name, o.quantity,
        {"cut": o.cut or 0, "by": o.cut_by, "at": o.cut_at.isoformat() if o.cut_at else None},
        (part.drawing_location or part.file_location or "") if part else "", files,
    )
    requester = o.requested_by
    item.update({
        "requestId": o.id,
        "requestedBy": _user_name(requester) if requester else "",
        "projectId": o.project_id,
        "projectCode": o.project.code if o.project else None,
        "notes": o.notes or "",
        "createdAt": o.created_at.isoformat() if o.created_at else None,
    })
    return item


@router.get("/requests")
def list_laser_requests(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Open laser-cut requests, oldest first (the laser operator's queue)."""
    orders = (
        db.query(OrderRequest)
        .filter(OrderRequest.kind == "laser", OrderRequest.status.in_(OPEN_REQUEST_STATUSES))
        .order_by(OrderRequest.created_at)
        .all()
    )
    files = _files_by_part([o.part_id for o in orders if o.part_id], db)
    return [_request_dict(o, files.get(o.part_id, [])) for o in orders]


@router.put("/requests/{order_id}")
def set_request_cut(order_id: str, body: CutIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Record pieces cut for a laser request; cutting all of them closes the request."""
    o = db.query(OrderRequest).filter(OrderRequest.id == order_id, OrderRequest.kind == "laser").with_for_update().first()
    if not o:
        raise HTTPException(status_code=404, detail="Cererea nu există")
    o.cut = min(body.cut, o.quantity)
    o.cut_by = _user_name(user)
    o.cut_at = datetime.now(timezone.utc)
    if o.cut >= o.quantity:
        o.status = "received"
    elif o.status == "received":
        o.status = "approved"
    db.commit()
    db.refresh(o)
    return _request_dict(o, _files_by_part([o.part_id], db).get(o.part_id, []) if o.part_id else [])


# ─── Project laser lists ───────────────────────────────────────────────────────

@router.get("")
def list_laser(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Laser-cut parts for every active project (projects with nothing to cut are left out)."""
    projects = (
        db.query(Project)
        .filter(Project.status.in_(ACTIVE_STATUSES))
        .order_by(Project.deadline, Project.code)
        .all()
    )
    out = [_project_laser(p, db) for p in projects]
    return [p for p in out if p["items"]]


@router.get("/{project_id}")
def get_project_laser(project_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return _project_laser(p, db)


@router.put("/{project_id}/{part_id}")
def set_cut(
    project_id: str,
    part_id: str,
    body: CutIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Record how many pieces of a part are cut. Completing a part ticks its laser production step(s)."""
    p = db.query(Project).filter(Project.id == project_id).with_for_update().first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    item = next((i for i in _collect_project_laser_parts(p, db) if i["entity_id"] == part_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Piesa nu e în lista laser a proiectului")

    qty = item["quantity"]
    cut = min(body.cut, qty)
    progress = dict(p.laser_progress or {})
    was_done = int((progress.get(part_id) or {}).get("cut", 0)) >= qty
    now = datetime.now(timezone.utc).isoformat()
    who = _user_name(user)
    if cut == 0:
        progress.pop(part_id, None)
    else:
        progress[part_id] = {"cut": cut, "by": who, "at": now}
    p.laser_progress = progress
    flag_modified(p, "laser_progress")

    is_done = cut >= qty
    if is_done != was_done:
        part = db.query(Part).filter(Part.id == part_id).first()
        keys = _laser_step_keys(part, db) if part else []
        steps = list(p.steps_completed or [])
        if is_done:
            steps += [k for k in keys if k not in steps]
        else:
            steps = [s for s in steps if s not in keys]
        p.steps_completed = steps
        flag_modified(p, "steps_completed")

    activity = list(p.activity or [])
    activity.append({
        "id": str(uuid.uuid4()),
        "action": f"Tăiere laser: {item['name']} — {cut}/{qty} buc",
        "user": who,
        "timestamp": now,
    })
    p.activity = activity
    flag_modified(p, "activity")

    db.commit()
    return next(i for i in _project_laser(p, db)["items"] if i["partId"] == part_id)
