import uuid
from sqlalchemy import Column, String, DateTime, Text, Integer, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

ORDER_KINDS = ("part", "tool", "laser", "other")
ORDER_STATUSES = ("pending", "approved", "ordered", "received", "rejected")


class OrderRequest(Base):
    __tablename__ = "order_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    item_name = Column(String(300), nullable=False)
    kind = Column(String(20), nullable=False, default="part")      # part | tool | laser | other
    quantity = Column(Integer, nullable=False, default=1)
    cut = Column(Integer, nullable=False, default=0)               # laser requests: pieces cut so far
    cut_by = Column(String(200), nullable=True)
    cut_at = Column(DateTime(timezone=True), nullable=True)
    unit = Column(String(20), nullable=False, default="buc")
    part_id = Column(String(36), ForeignKey("parts.id", ondelete="SET NULL"), nullable=True)  # catalog part, if picked
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="pending")  # see ORDER_STATUSES
    response_note = Column(Text, nullable=True)
    requested_by_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    handled_by_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    project = relationship("Project")
    part = relationship("Part")
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    handled_by = relationship("User", foreign_keys=[handled_by_id])
