"""add cars table

Revision ID: t0u1v2w3x4y5
Revises: s9t0u1v2w3x4
Create Date: 2026-12-26

"""
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import false


revision: str = 't0u1v2w3x4y5'
down_revision: Union[str, None] = 's9t0u1v2w3x4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("cars"):
        return
    op.create_table(
        "cars",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("plate_number", sa.String(20), nullable=False, unique=True),
        sa.Column("brand", sa.String(100), server_default=""),
        sa.Column("model", sa.String(100), server_default=""),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("vin", sa.String(50), server_default=""),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.Column("is_company_owned", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("owner_name", sa.String(200), server_default=""),
        sa.Column("driver", sa.String(200), server_default=""),
        sa.Column("rca_expiry", sa.Date(), nullable=True),
        sa.Column("casco_expiry", sa.Date(), nullable=True),
        sa.Column("itp_expiry", sa.Date(), nullable=True),
        sa.Column("rovinieta_expiry", sa.Date(), nullable=True),
        sa.Column("service_due", sa.Date(), nullable=True),
        sa.Column("has_first_aid_kit", sa.Boolean(), nullable=False, server_default=false()),
        sa.Column("first_aid_kit_expiry", sa.Date(), nullable=True),
        sa.Column("has_extinguisher", sa.Boolean(), nullable=False, server_default=false()),
        sa.Column("extinguisher_expiry", sa.Date(), nullable=True),
        sa.Column("triangles_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vests_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("cars")
