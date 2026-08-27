"""add_ignored_to_eventstatusenum

Revision ID: 2daa7c649f7d
Revises: 0e03a62b26c2
Create Date: 2026-08-27 10:27:17.091626

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2daa7c649f7d'
down_revision: Union[str, Sequence[str], None] = '0e03a62b26c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE eventstatusenum ADD VALUE IF NOT EXISTS 'IGNORED'")
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
