"""add optional report training-data consent

Revision ID: 20261210_consent
Revises: 60c3a102958b
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261210_consent"
down_revision: Union[str, Sequence[str], None] = "60c3a102958b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "reports",
        sa.Column("training_data_consent", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("reports", "training_data_consent")
