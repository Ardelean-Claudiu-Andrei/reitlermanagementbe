"""laser-cut progress on projects, part material/thickness, order requests

Revision ID: v2w3x4y5z6a7
Revises: u1v2w3x4y5z6
Create Date: 2026-12-27

"""
from typing import Union

import sqlalchemy as sa
from alembic import op


revision: str = 'v2w3x4y5z6a7'
down_revision: Union[str, None] = 'u1v2w3x4y5z6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if "laser_progress" not in {c["name"] for c in insp.get_columns("projects")}:
        op.add_column("projects", sa.Column("laser_progress", sa.JSON(), nullable=True))
    part_cols = {c["name"] for c in insp.get_columns("parts")}
    if "material" not in part_cols:
        op.add_column("parts", sa.Column("material", sa.String(100), server_default=""))
    if "thickness" not in part_cols:
        op.add_column("parts", sa.Column("thickness", sa.Float(), nullable=True))
    if not insp.has_table("order_requests"):
        op.create_table(
            "order_requests",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("item_name", sa.String(300), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False, server_default="part"),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("unit", sa.String(20), nullable=False, server_default="buc"),
            sa.Column("part_id", sa.String(36), sa.ForeignKey("parts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("response_note", sa.Text(), nullable=True),
            sa.Column("requested_by_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("handled_by_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_order_requests_status", "order_requests", ["status"])


def downgrade() -> None:
    op.drop_index("ix_order_requests_status", table_name="order_requests")
    op.drop_table("order_requests")
    op.drop_column("parts", "thickness")
    op.drop_column("parts", "material")
    op.drop_column("projects", "laser_progress")
