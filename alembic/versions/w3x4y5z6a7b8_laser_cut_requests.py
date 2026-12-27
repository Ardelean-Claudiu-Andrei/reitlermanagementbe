"""laser-cut progress on order requests

Revision ID: w3x4y5z6a7b8
Revises: v2w3x4y5z6a7
Create Date: 2026-12-27

"""
from typing import Union

import sqlalchemy as sa
from alembic import op


revision: str = 'w3x4y5z6a7b8'
down_revision: Union[str, None] = 'v2w3x4y5z6a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("order_requests")}
    if "cut" not in cols:
        op.add_column("order_requests", sa.Column("cut", sa.Integer(), nullable=False, server_default="0"))
    if "cut_by" not in cols:
        op.add_column("order_requests", sa.Column("cut_by", sa.String(200), nullable=True))
    if "cut_at" not in cols:
        op.add_column("order_requests", sa.Column("cut_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for col in ("cut_at", "cut_by", "cut"):
        op.drop_column("order_requests", col)
