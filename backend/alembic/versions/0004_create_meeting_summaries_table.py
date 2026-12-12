"""Create meeting_summaries table for Phase 5 AI meeting summarization.

Revision ID: 0004_meeting_summaries
Revises: 0003_transcripts_tables
Create Date: 2026-12-12 04:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_meeting_summaries"
down_revision: Union[str, None] = "0003_transcripts_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create `meeting_summaries` table with 1-to-1 meeting FK cascade and JSON fields."""
    op.create_table(
        "meeting_summaries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=True),
        sa.Column("overview", sa.Text(), nullable=False),
        sa.Column("detailed_summary", sa.JSON(), nullable=False),
        sa.Column("key_points", sa.JSON(), nullable=False),
        sa.Column("decisions", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_summaries_meeting_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_meeting_summaries_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_summaries"),
        sa.UniqueConstraint("meeting_id", name="uq_meeting_summaries_meeting_id"),
    )
    op.create_index(
        "ix_meeting_summaries_meeting_id",
        "meeting_summaries",
        ["meeting_id"],
        unique=True,
    )
    op.create_index(
        "ix_meeting_summaries_user_id",
        "meeting_summaries",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop `meeting_summaries` table and indexes cleanly."""
    op.drop_index("ix_meeting_summaries_user_id", table_name="meeting_summaries")
    op.drop_index("ix_meeting_summaries_meeting_id", table_name="meeting_summaries")
    op.drop_table("meeting_summaries")
