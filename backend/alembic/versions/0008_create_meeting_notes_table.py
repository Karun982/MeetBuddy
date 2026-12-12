"""Create meeting_notes table for Phase 8 Meeting Notepad.

Revision ID: 0008_meeting_notes
Revises: 0007_conversation_intelligence
Create Date: 2026-12-12 22:25:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0008_meeting_notes"
down_revision: Union[str, None] = "0007_conversation_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create `meeting_notes` table with unique `(meeting_id, user_id)` constraint and cascades."""
    op.create_table(
        "meeting_notes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_notes_meeting_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_meeting_notes_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_notes"),
        sa.UniqueConstraint(
            "meeting_id",
            "user_id",
            name="uq_meeting_notes_meeting_user",
        ),
    )
    op.create_index(
        "ix_meeting_notes_meeting_id",
        "meeting_notes",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_notes_user_id",
        "meeting_notes",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop `meeting_notes` table cleanly."""
    op.drop_index("ix_meeting_notes_user_id", table_name="meeting_notes")
    op.drop_index("ix_meeting_notes_meeting_id", table_name="meeting_notes")
    op.drop_table("meeting_notes")
