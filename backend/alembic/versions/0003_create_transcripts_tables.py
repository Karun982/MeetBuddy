"""Create transcripts and transcript_segments tables for Phase 4 transcription engine.

Revision ID: 0003_transcripts_tables
Revises: 0002_meetings_table
Create Date: 2026-12-12 03:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_transcripts_tables"
down_revision: Union[str, None] = "0002_meetings_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create `transcripts` and `transcript_segments` tables with FK cascades and constraints."""
    op.create_table(
        "transcripts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("full_text", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("has_speaker_labels", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("duration", sa.Float(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "duration IS NULL OR duration >= 0",
            name="ck_transcripts_duration_non_negative",
        ),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_id", name="uq_transcripts_meeting_id"),
    )
    op.create_index("ix_transcripts_meeting_id", "transcripts", ["meeting_id"], unique=True)
    op.create_index("ix_transcripts_user_id", "transcripts", ["user_id"], unique=False)
    op.create_index("ix_transcripts_status", "transcripts", ["status"], unique=False)

    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("transcript_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("speaker_label", sa.String(length=64), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("start_time", sa.Float(), nullable=True),
        sa.Column("end_time", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_transcript_segments_sequence_non_negative",
        ),
        sa.CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_transcript_segments_start_non_negative",
        ),
        sa.CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_transcript_segments_end_non_negative",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="ck_transcript_segments_confidence_range",
        ),
        sa.ForeignKeyConstraint(["transcript_id"], ["transcripts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "transcript_id",
            "sequence_number",
            name="uq_transcript_segments_transcript_seq",
        ),
    )
    op.create_index(
        "ix_transcript_segments_transcript_id",
        "transcript_segments",
        ["transcript_id"],
        unique=False,
    )
    op.create_index(
        "ix_transcript_segments_transcript_id_seq",
        "transcript_segments",
        ["transcript_id", "sequence_number"],
        unique=False,
    )


def downgrade() -> None:
    """Drop `transcript_segments` and `transcripts` tables cleanly."""
    op.drop_index("ix_transcript_segments_transcript_id_seq", table_name="transcript_segments")
    op.drop_index("ix_transcript_segments_transcript_id", table_name="transcript_segments")
    op.drop_table("transcript_segments")

    op.drop_index("ix_transcripts_status", table_name="transcripts")
    op.drop_index("ix_transcripts_user_id", table_name="transcripts")
    op.drop_index("ix_transcripts_meeting_id", table_name="transcripts")
    op.drop_table("transcripts")
