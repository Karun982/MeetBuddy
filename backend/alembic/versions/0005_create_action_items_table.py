"""Create action_items table for Phase 6 Action Item Detection & Task Management.

Revision ID: 0005_action_items
Revises: 0004_meeting_summaries
Create Date: 2026-12-12 05:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_action_items"
down_revision: Union[str, None] = "0004_meeting_summaries"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create `action_items` table with constraints, cascades, and dashboard indexes."""
    op.create_table(
        "action_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("meeting_id", sa.String(length=36), nullable=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("assignee", sa.String(length=120), nullable=True),
        sa.Column("assignee_user_id", sa.String(length=36), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column(
            "priority",
            sa.String(length=16),
            nullable=False,
            server_default="medium",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "source_type",
            sa.String(length=24),
            nullable=False,
            server_default="manual",
        ),
        sa.Column("source_speaker", sa.String(length=120), nullable=True),
        sa.Column("source_timestamp", sa.Float(), nullable=True),
        sa.Column("source_context", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_action_items_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_action_items_priority",
        ),
        sa.CheckConstraint(
            "source_type IN ('ai_generated', 'manual')",
            name="ck_action_items_source_type",
        ),
        sa.CheckConstraint(
            "source_timestamp IS NULL OR source_timestamp >= 0",
            name="ck_action_items_source_timestamp_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name="fk_action_items_meeting_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_action_items_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["assignee_user_id"],
            ["users.id"],
            name="fk_action_items_assignee_user_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_action_items"),
    )

    op.create_index("ix_action_items_meeting_id", "action_items", ["meeting_id"])
    op.create_index("ix_action_items_user_id", "action_items", ["user_id"])
    op.create_index(
        "ix_action_items_assignee_user_id",
        "action_items",
        ["assignee_user_id"],
    )
    op.create_index("ix_action_items_due_date", "action_items", ["due_date"])
    op.create_index("ix_action_items_priority", "action_items", ["priority"])
    op.create_index("ix_action_items_status", "action_items", ["status"])
    op.create_index(
        "ix_action_items_user_status",
        "action_items",
        ["user_id", "status"],
    )
    op.create_index(
        "ix_action_items_user_due_date",
        "action_items",
        ["user_id", "due_date"],
    )
    op.create_index(
        "ix_action_items_meeting_created",
        "action_items",
        ["meeting_id", "created_at"],
    )


def downgrade() -> None:
    """Drop `action_items` table and all indexes cleanly."""
    op.drop_index("ix_action_items_meeting_created", table_name="action_items")
    op.drop_index("ix_action_items_user_due_date", table_name="action_items")
    op.drop_index("ix_action_items_user_status", table_name="action_items")
    op.drop_index("ix_action_items_status", table_name="action_items")
    op.drop_index("ix_action_items_priority", table_name="action_items")
    op.drop_index("ix_action_items_due_date", table_name="action_items")
    op.drop_index("ix_action_items_assignee_user_id", table_name="action_items")
    op.drop_index("ix_action_items_user_id", table_name="action_items")
    op.drop_index("ix_action_items_meeting_id", table_name="action_items")
    op.drop_table("action_items")
