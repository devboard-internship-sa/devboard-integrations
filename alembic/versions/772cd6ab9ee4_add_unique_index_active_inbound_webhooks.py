"""add_unique_index_active_inbound_webhooks

Revision ID: 772cd6ab9ee4
Revises: 6488baf05015
Create Date: 2026-08-31 10:50:50.759074

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '772cd6ab9ee4'
down_revision: Union[str, Sequence[str], None] = '6488baf05015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "uq_inbound_webhooks_project_provider_active",
        "inbound_webhooks",
        ["project_id", "provider"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_inbound_webhooks_project_provider_active",
        table_name="inbound_webhooks",
    )
