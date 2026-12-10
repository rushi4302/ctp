"""add explicit demonstration-data flag to reports and civic issues

Additive only: new nullable-safe boolean columns default to false, so every
existing row keeps its current meaning (real unless title/locality markers say
otherwise).

Revision ID: 20261211_demo_flag
Revises: 20261210_consent
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_demo_flag"
down_revision: Union[str, Sequence[str], None] = "20261210_consent"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "reports",
        sa.Column("is_demo_data", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "civic_issues",
        sa.Column("is_demo_data", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("civic_issues", "is_demo_data")
    op.drop_column("reports", "is_demo_data")
