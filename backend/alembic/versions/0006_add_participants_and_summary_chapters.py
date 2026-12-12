"""Add meeting_participants table and summary topics/chapters columns.

Revision ID: 0006_participants_chapters
Revises: 0005_action_items
Create Date: 2026-12-12 06:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0006_participants_chapters"
down_revision: Union[str, None] = "0005_action_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create `meeting_participants` table and add `topics` / `chapters` to `meeting_summaries`."""
    op.create_table(
        "meeting_participants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_participants_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_participants"),
        sa.UniqueConstraint(
            "meeting_id",
            "name",
            name="uq_meeting_participants_meeting_name",
        ),
    )
    op.create_index(
        "ix_meeting_participants_meeting_id",
        "meeting_participants",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_participants_name",
        "meeting_participants",
        ["name"],
        unique=False,
    )

    with op.batch_alter_table("meeting_summaries") as batch_op:
        batch_op.add_column(
            sa.Column("topics", sa.JSON(), nullable=False, server_default="[]")
        )
        batch_op.add_column(
            sa.Column("chapters", sa.JSON(), nullable=False, server_default="[]")
        )


def downgrade() -> None:
    """Remove `topics` / `chapters` from `meeting_summaries` and drop `meeting_participants`."""
    with op.batch_alter_table("meeting_summaries") as batch_op:
        batch_op.drop_column("chapters")
        batch_op.drop_column("topics")

    op.drop_index("ix_meeting_participants_name", table_name="meeting_participants")
    op.drop_index(
        "ix_meeting_participants_meeting_id", table_name="meeting_participants"
    )
    op.drop_table("meeting_participants")
