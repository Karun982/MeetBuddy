"""Create meetings table for Phase 3 meeting management and recording metadata.

Revision ID: 0002_meetings_table
Revises: 0001_auth_tables
Create Date: 2026-12-12 01:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_meetings_table"
down_revision: Union[str, None] = "0001_auth_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the `meetings` table with user foreign key, check constraints, and indexes."""
    op.create_table(
        "meetings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("meeting_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration", sa.Integer(), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("stored_filename", sa.String(length=255), nullable=True),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("file_type", sa.String(length=16), nullable=True),
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "duration IS NULL OR duration >= 0",
            name="ck_meetings_duration_non_negative",
        ),
        sa.CheckConstraint(
            "file_size IS NULL OR file_size > 0",
            name="ck_meetings_file_size_positive",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename", name="uq_meetings_stored_filename"),
    )
    op.create_index("ix_meetings_user_id", "meetings", ["user_id"], unique=False)
    op.create_index("ix_meetings_meeting_date", "meetings", ["meeting_date"], unique=False)
    op.create_index("ix_meetings_status", "meetings", ["status"], unique=False)
    op.create_index(
        "ix_meetings_user_id_meeting_date",
        "meetings",
        ["user_id", "meeting_date"],
        unique=False,
    )


def downgrade() -> None:
    """Drop `meetings` indexes and table cleanly."""
    op.drop_index("ix_meetings_user_id_meeting_date", table_name="meetings")
    op.drop_index("ix_meetings_status", table_name="meetings")
    op.drop_index("ix_meetings_meeting_date", table_name="meetings")
    op.drop_index("ix_meetings_user_id", table_name="meetings")
    op.drop_table("meetings")
