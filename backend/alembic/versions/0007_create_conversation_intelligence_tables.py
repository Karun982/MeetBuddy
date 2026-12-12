"""Create Phase 7 Topic & Conversation Intelligence tables.

Revision ID: 0007_conversation_intelligence
Revises: 0006_participants_chapters
Create Date: 2026-12-12 07:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0007_conversation_intelligence"
down_revision: Union[str, None] = "0006_participants_chapters"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create normalized Phase 7 intelligence tables with cascades and integrity checks."""
    # 1. Parent 1-to-1 container + Conversation Intelligence Overview
    op.create_table(
        "meeting_intelligence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=True),
        sa.Column("transcript_fingerprint", sa.String(length=64), nullable=True),
        sa.Column(
            "has_speaker_labels",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "has_timestamps",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "timing_precision",
            sa.String(length=16),
            nullable=False,
            server_default="unavailable",
        ),
        sa.Column("main_themes", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("important_decisions", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("major_blockers", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("unresolved_questions", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column(
            "important_conclusions", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column(
            "further_discussion_topics", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "timing_precision IN ('exact', 'estimated', 'unavailable')",
            name="ck_meeting_intelligence_timing_precision",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_intelligence_meeting_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_meeting_intelligence_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_intelligence"),
        sa.UniqueConstraint("meeting_id", name="uq_meeting_intelligence_meeting_id"),
    )
    op.create_index(
        "ix_meeting_intelligence_meeting_id",
        "meeting_intelligence",
        ["meeting_id"],
        unique=True,
    )
    op.create_index(
        "ix_meeting_intelligence_user_id",
        "meeting_intelligence",
        ["user_id"],
        unique=False,
    )

    # 2. Feature A — Automatic Topic Extraction
    op.create_table(
        "meeting_topics",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("intelligence_id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("subtopics", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("speakers", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("start_time", sa.Float(), nullable=True),
        sa.Column("end_time", sa.Float(), nullable=True),
        sa.Column("timestamps", sa.JSON(), nullable=False, server_default="[]"),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_topics_seq_non_negative",
        ),
        sa.CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_meeting_topics_start_non_negative",
        ),
        sa.CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_meeting_topics_end_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["intelligence_id"],
            ["meeting_intelligence.id"],
            name="fk_meeting_topics_intelligence_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_topics_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_topics"),
        sa.UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_topics_intelligence_seq",
        ),
    )
    op.create_index(
        "ix_meeting_topics_intelligence_id",
        "meeting_topics",
        ["intelligence_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_topics_meeting_id",
        "meeting_topics",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_topics_meeting_seq",
        "meeting_topics",
        ["meeting_id", "sequence_number"],
        unique=False,
    )

    # 3. Feature B — Chronological Meeting Chapters & Timeline
    op.create_table(
        "meeting_chapters",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("intelligence_id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("start_time", sa.Float(), nullable=True),
        sa.Column("end_time", sa.Float(), nullable=True),
        sa.Column("related_topics", sa.JSON(), nullable=False, server_default="[]"),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_chapters_seq_non_negative",
        ),
        sa.CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_meeting_chapters_start_non_negative",
        ),
        sa.CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_meeting_chapters_end_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["intelligence_id"],
            ["meeting_intelligence.id"],
            name="fk_meeting_chapters_intelligence_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_chapters_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_chapters"),
        sa.UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_chapters_intelligence_seq",
        ),
    )
    op.create_index(
        "ix_meeting_chapters_intelligence_id",
        "meeting_chapters",
        ["intelligence_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_chapters_meeting_id",
        "meeting_chapters",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_chapters_meeting_seq",
        "meeting_chapters",
        ["meeting_id", "sequence_number"],
        unique=False,
    )

    # 4. Feature C — Key Moments & Important Discussions
    op.create_table(
        "meeting_key_moments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("intelligence_id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column(
            "category",
            sa.String(length=32),
            nullable=False,
            server_default="discussion_point",
        ),
        sa.Column("speaker", sa.String(length=120), nullable=True),
        sa.Column("timestamp", sa.Float(), nullable=True),
        sa.Column("transcript_excerpt", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_key_moments_seq_non_negative",
        ),
        sa.CheckConstraint(
            "timestamp IS NULL OR timestamp >= 0",
            name="ck_meeting_key_moments_timestamp_non_negative",
        ),
        sa.CheckConstraint(
            "category IN ('decision', 'announcement', 'discussion_point', 'blocker', "
            "'agreement', 'disagreement', 'conclusion')",
            name="ck_meeting_key_moments_category",
        ),
        sa.ForeignKeyConstraint(
            ["intelligence_id"],
            ["meeting_intelligence.id"],
            name="fk_meeting_key_moments_intelligence_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_key_moments_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_key_moments"),
        sa.UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_key_moments_intelligence_seq",
        ),
    )
    op.create_index(
        "ix_meeting_key_moments_intelligence_id",
        "meeting_key_moments",
        ["intelligence_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_key_moments_meeting_id",
        "meeting_key_moments",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_key_moments_category",
        "meeting_key_moments",
        ["category"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_key_moments_meeting_seq",
        "meeting_key_moments",
        ["meeting_id", "sequence_number"],
        unique=False,
    )

    # 5. Feature D — Questions & Resolution Tracking
    op.create_table(
        "meeting_questions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("intelligence_id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("asked_by", sa.String(length=120), nullable=True),
        sa.Column("timestamp", sa.Float(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="unresolved",
        ),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("answered_by", sa.String(length=120), nullable=True),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_questions_seq_non_negative",
        ),
        sa.CheckConstraint(
            "timestamp IS NULL OR timestamp >= 0",
            name="ck_meeting_questions_timestamp_non_negative",
        ),
        sa.CheckConstraint(
            "status IN ('answered', 'unresolved', 'partially_answered')",
            name="ck_meeting_questions_status",
        ),
        sa.ForeignKeyConstraint(
            ["intelligence_id"],
            ["meeting_intelligence.id"],
            name="fk_meeting_questions_intelligence_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_questions_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_questions"),
        sa.UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_questions_intelligence_seq",
        ),
    )
    op.create_index(
        "ix_meeting_questions_intelligence_id",
        "meeting_questions",
        ["intelligence_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_questions_meeting_id",
        "meeting_questions",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_questions_status",
        "meeting_questions",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_questions_meeting_seq",
        "meeting_questions",
        ["meeting_id", "sequence_number"],
        unique=False,
    )

    # 6. Feature E — Speaker Contribution Insights
    op.create_table(
        "meeting_speaker_insights",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("intelligence_id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("speaker_name", sa.String(length=120), nullable=False),
        sa.Column(
            "segment_count", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("speaking_duration_seconds", sa.Float(), nullable=True),
        sa.Column("speaking_percentage", sa.Float(), nullable=True),
        sa.Column(
            "duration_is_estimated",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("main_topics", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("key_contributions", sa.JSON(), nullable=False, server_default="[]"),
        sa.CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_speaker_insights_seq_non_negative",
        ),
        sa.CheckConstraint(
            "segment_count >= 0",
            name="ck_meeting_speaker_insights_segments_non_negative",
        ),
        sa.CheckConstraint(
            "speaking_duration_seconds IS NULL OR speaking_duration_seconds >= 0",
            name="ck_meeting_speaker_insights_duration_non_negative",
        ),
        sa.CheckConstraint(
            "speaking_percentage IS NULL OR "
            "(speaking_percentage >= 0.0 AND speaking_percentage <= 100.0)",
            name="ck_meeting_speaker_insights_pct_range",
        ),
        sa.ForeignKeyConstraint(
            ["intelligence_id"],
            ["meeting_intelligence.id"],
            name="fk_meeting_speaker_insights_intelligence_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_meeting_speaker_insights_meeting_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_meeting_speaker_insights"),
        sa.UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_speaker_insights_intelligence_seq",
        ),
        sa.UniqueConstraint(
            "intelligence_id",
            "speaker_name",
            name="uq_meeting_speaker_insights_intelligence_name",
        ),
    )
    op.create_index(
        "ix_meeting_speaker_insights_intelligence_id",
        "meeting_speaker_insights",
        ["intelligence_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_speaker_insights_meeting_id",
        "meeting_speaker_insights",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_meeting_speaker_insights_meeting_seq",
        "meeting_speaker_insights",
        ["meeting_id", "sequence_number"],
        unique=False,
    )


def downgrade() -> None:
    """Drop Phase 7 conversation intelligence tables cleanly in reverse dependency order."""
    op.drop_index(
        "ix_meeting_speaker_insights_meeting_seq",
        table_name="meeting_speaker_insights",
    )
    op.drop_index(
        "ix_meeting_speaker_insights_meeting_id",
        table_name="meeting_speaker_insights",
    )
    op.drop_index(
        "ix_meeting_speaker_insights_intelligence_id",
        table_name="meeting_speaker_insights",
    )
    op.drop_table("meeting_speaker_insights")

    op.drop_index("ix_meeting_questions_meeting_seq", table_name="meeting_questions")
    op.drop_index("ix_meeting_questions_status", table_name="meeting_questions")
    op.drop_index("ix_meeting_questions_meeting_id", table_name="meeting_questions")
    op.drop_index(
        "ix_meeting_questions_intelligence_id", table_name="meeting_questions"
    )
    op.drop_table("meeting_questions")

    op.drop_index(
        "ix_meeting_key_moments_meeting_seq", table_name="meeting_key_moments"
    )
    op.drop_index("ix_meeting_key_moments_category", table_name="meeting_key_moments")
    op.drop_index("ix_meeting_key_moments_meeting_id", table_name="meeting_key_moments")
    op.drop_index(
        "ix_meeting_key_moments_intelligence_id", table_name="meeting_key_moments"
    )
    op.drop_table("meeting_key_moments")

    op.drop_index("ix_meeting_chapters_meeting_seq", table_name="meeting_chapters")
    op.drop_index("ix_meeting_chapters_meeting_id", table_name="meeting_chapters")
    op.drop_index("ix_meeting_chapters_intelligence_id", table_name="meeting_chapters")
    op.drop_table("meeting_chapters")

    op.drop_index("ix_meeting_topics_meeting_seq", table_name="meeting_topics")
    op.drop_index("ix_meeting_topics_meeting_id", table_name="meeting_topics")
    op.drop_index("ix_meeting_topics_intelligence_id", table_name="meeting_topics")
    op.drop_table("meeting_topics")

    op.drop_index(
        "ix_meeting_intelligence_user_id", table_name="meeting_intelligence"
    )
    op.drop_index(
        "ix_meeting_intelligence_meeting_id", table_name="meeting_intelligence"
    )
    op.drop_table("meeting_intelligence")
