"""Initial hardened COVACH PostgreSQL/SQLite schema with owner_id isolation.

Revision ID: 0001_initial_covach_schema
Revises:
Create Date: 2026-12-17
"""

from typing import Sequence, Union
from alembic import op
from app.database.db import Base
from app.models import entities  # noqa: F401

revision: str = "0001_initial_covach_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
