"""car document start dates and multi-country vignettes

Revision ID: u1v2w3x4y5z6
Revises: t0u1v2w3x4y5
Create Date: 2026-12-26

"""
import json
from typing import Union

import sqlalchemy as sa
from alembic import op


revision: str = 'u1v2w3x4y5z6'
down_revision: Union[str, None] = 't0u1v2w3x4y5'
branch_labels = None
depends_on = None


def _columns(conn) -> set:
    return {c["name"] for c in sa.inspect(conn).get_columns("cars")}


def upgrade() -> None:
    conn = op.get_bind()
    existing = _columns(conn)
    for col in ("rca_start", "casco_start", "itp_start"):
        if col not in existing:
            op.add_column("cars", sa.Column(col, sa.Date(), nullable=True))
    if "vignettes" not in existing:
        op.add_column("cars", sa.Column("vignettes", sa.JSON(), nullable=True))

    if "rovinieta_expiry" in existing:
        rows = conn.execute(sa.text("SELECT id, rovinieta_expiry FROM cars WHERE rovinieta_expiry IS NOT NULL")).fetchall()
        for car_id, expiry in rows:
            data = json.dumps([{"country": "RO", "startDate": None, "expiryDate": expiry.isoformat()}])
            conn.execute(sa.text("UPDATE cars SET vignettes = :v WHERE id = :id"), {"v": data, "id": car_id})
        op.drop_column("cars", "rovinieta_expiry")


def downgrade() -> None:
    conn = op.get_bind()
    op.add_column("cars", sa.Column("rovinieta_expiry", sa.Date(), nullable=True))
    rows = conn.execute(sa.text("SELECT id, vignettes FROM cars WHERE vignettes IS NOT NULL")).fetchall()
    for car_id, raw in rows:
        items = json.loads(raw) if isinstance(raw, str) else raw
        ro = [v for v in items or [] if v.get("country", "").upper() in ("RO", "ROMÂNIA", "ROMANIA")]
        if ro:
            conn.execute(sa.text("UPDATE cars SET rovinieta_expiry = :d WHERE id = :id"),
                         {"d": max(v["expiryDate"] for v in ro), "id": car_id})
    for col in ("vignettes", "itp_start", "casco_start", "rca_start"):
        op.drop_column("cars", col)
