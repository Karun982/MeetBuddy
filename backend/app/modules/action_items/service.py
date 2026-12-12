"""
Core Action Item Detection & Task Management service layer (Phase 6).

Architecture & Separation of Responsibilities:
- `router.py` handles HTTP params, status codes, and FastAPI dependencies.
- `service.py` (this file) handles transcript validation, reusing Phase 5's
  Gemini client for extraction, duplicate filtering, manual task creation,
  multi-criteria dashboard filtering, partial updates, and safe deletion.
- `prompts.py` and `utils.py` keep prompt text, payload parsing, assignee
  mapping, and duplicate matching isolated and easy to test.
"""

import uuid
from datetime import date
from typing import Callable, List, Optional, Sequence

from fastapi import status
from sqlalchemy import case
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import emit_notification_safely
from app.modules.action_items.models import (
    ActionItem,
    ActionItemPriority,
    ActionItemSourceType,
    ActionItemStatus,
)
from app.modules.action_items.prompts import (
    ACTION_ITEM_SYSTEM_INSTRUCTION,
    build_action_item_extraction_prompt,
)
from app.modules.action_items.schemas import (
    ActionItemCreateRequest,
    ActionItemDeleteResponse,
    ActionItemExtractionResponse,
    ActionItemListResponse,
    ActionItemOverviewCounts,
    ActionItemResponse,
    ActionItemUpdateRequest,
    GeminiActionItemsOutput,
)
from app.modules.action_items.utils import (
    is_duplicate_action_item,
    parse_and_validate_action_items_payload,
    resolve_assignee_user_id,
)
from app.modules.authentication.models import User, utc_now
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
    build_action_items_response_schema,
)
from app.modules.intelligence.prompts import format_transcript_for_prompt
from app.modules.intelligence.service import get_gemini_summarization_service
from app.modules.meetings.models import Meeting
from app.modules.transcription.models import TranscriptionStatus
from app.modules.transcription.service import get_transcript_for_meeting

logger = get_logger(__name__)


def serialize_action_item(
    item: ActionItem,
    *,
    meeting_title: Optional[str] = None,
) -> ActionItemResponse:
    """Convert an `ActionItem` ORM record into a clean `ActionItemResponse`."""
    resolved_title = meeting_title
    if resolved_title is None and item.meeting is not None:
        resolved_title = item.meeting.title

    return ActionItemResponse(
        id=item.id,
        meeting_id=item.meeting_id,
        meeting_title=resolved_title,
        user_id=item.user_id,
        title=item.title,
        description=item.description,
        assignee=item.assignee,
        assignee_user_id=item.assignee_user_id,
        due_date=item.due_date,
        priority=item.priority,
        status=item.status,
        source_type=item.source_type,
        source_speaker=item.source_speaker,
        source_timestamp=item.source_timestamp,
        source_context=item.source_context,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _compute_overview_counts(
    items: Sequence[ActionItem],
) -> ActionItemOverviewCounts:
    """Compute total, pending, in-progress, and completed task counts."""
    pending = 0
    in_progress = 0
    completed = 0
    for item in items:
        if item.status == ActionItemStatus.PENDING.value:
            pending += 1
        elif item.status == ActionItemStatus.IN_PROGRESS.value:
            in_progress += 1
        elif item.status == ActionItemStatus.COMPLETED.value:
            completed += 1

    return ActionItemOverviewCounts(
        total=len(items),
        pending=pending,
        in_progress=in_progress,
        completed=completed,
    )


def _default_task_ordering():
    """
    Consistent task ordering for Meeting Details and the Tasks dashboard:
    1. Active tasks (`pending`, `in_progress`) before `completed`
    2. Earliest due date first (tasks without a due date placed after dated ones)
    3. Newest created tasks first as tie-breaker
    """
    completed_rank = case(
        (ActionItem.status == ActionItemStatus.COMPLETED.value, 1),
        else_=0,
    )
    missing_due_rank = case(
        (ActionItem.due_date.is_(None), 1),
        else_=0,
    )
    return (
        completed_rank.asc(),
        missing_due_rank.asc(),
        ActionItem.due_date.asc(),
        ActionItem.created_at.desc(),
    )


def _load_ready_transcript_for_action_items(
    db: Session,
    meeting: Meeting,
) -> tuple[str, bool]:
    """
    Load the meeting's canonical Phase 4 transcript, ensure transcription is
    `completed` with non-empty text, and format it with speaker labels & timestamps.
    """
    transcript = get_transcript_for_meeting(db, meeting, include_segments=True)

    if transcript is None:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_AVAILABLE",
            message="Generate a transcript for this meeting before extracting action items.",
        )

    if transcript.status != TranscriptionStatus.COMPLETED.value:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_READY",
            message=(
                f"Cannot extract action items while transcription status is '{transcript.status}'. "
                "Wait for transcription to complete first."
            ),
        )

    formatted_text = format_transcript_for_prompt(
        full_text=transcript.full_text,
        segments=transcript.segments,
        has_speaker_labels=transcript.has_speaker_labels,
    )

    if not formatted_text:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_TRANSCRIPT",
            message="This meeting transcript contains no spoken text to analyze for action items.",
        )

    return formatted_text, transcript.has_speaker_labels


def extract_meeting_action_items(
    db: Session,
    meeting: Meeting,
    current_user: User,
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> ActionItemExtractionResponse:
    """
    Analyze a meeting's stored Phase 4 transcript using the shared Phase 5
    Gemini 3.5 Flash-Lite client, deduplicate against existing meeting tasks,
    and persist only new AI-generated action items in SQLite.

    Safety guarantees:
    - Never deletes existing manual tasks.
    - Never overwrites user-edited task titles, assignees, due dates, or statuses.
    - Skips duplicates both against stored meeting tasks and within the same Gemini batch.
    """
    transcript_text, has_speaker_labels = _load_ready_transcript_for_action_items(
        db, meeting
    )

    user_prompt = build_action_item_extraction_prompt(
        meeting_title=meeting.title,
        meeting_date=meeting.meeting_date,
        meeting_description=meeting.description,
        transcript_text=transcript_text,
        has_speaker_labels=has_speaker_labels,
        owner_name=current_user.full_name,
    )

    factory = gemini_service_factory or get_gemini_summarization_service
    gemini_service = factory()
    try:
        extracted_output: GeminiActionItemsOutput = (
            gemini_service.generate_structured_json(
                user_prompt,
                system_instruction=ACTION_ITEM_SYSTEM_INSTRUCTION,
                response_schema=build_action_items_response_schema(),
                validator=parse_and_validate_action_items_payload,
                operation_name="action_item_extraction",
            )
        )
    except GeminiServiceError as exc:
        raise AppException(
            status_code=exc.http_status,
            error_code=exc.error_code,
            message=exc.message,
        )

    existing_items = (
        db.query(ActionItem)
        .filter(
            ActionItem.meeting_id == meeting.id,
            ActionItem.user_id == current_user.id,
        )
        .all()
    )

    # Track both already-saved tasks and newly accepted tasks in this run to prevent duplicates
    comparison_pool: List[ActionItem] = list(existing_items)
    new_records: List[ActionItem] = []
    skipped_duplicates = 0

    for candidate in extracted_output.action_items:
        if is_duplicate_action_item(
            candidate_title=candidate.title,
            candidate_description=candidate.description,
            existing_items=comparison_pool,
        ):
            skipped_duplicates += 1
            continue

        matched_user_id = resolve_assignee_user_id(
            candidate.assignee,
            current_user,
        )

        record = ActionItem(
            meeting_id=meeting.id,
            user_id=current_user.id,
            title=candidate.title,
            description=candidate.description,
            assignee=candidate.assignee,
            assignee_user_id=matched_user_id,
            due_date=candidate.due_date,
            priority=candidate.priority.value,
            status=ActionItemStatus.PENDING.value,
            source_type=ActionItemSourceType.AI_GENERATED.value,
            source_speaker=candidate.source_speaker,
            source_timestamp=candidate.source_timestamp,
            source_context=candidate.source_context,
        )
        new_records.append(record)
        comparison_pool.append(record)

    if new_records:
        db.add_all(new_records)
        try:
            db.commit()
            for record in new_records:
                db.refresh(record)
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception(
                "Failed to persist extracted action items for meeting %s: %s",
                meeting.id,
                exc,
            )
            raise AppException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="DATABASE_ERROR",
                message="Could not save the extracted action items. Please try again.",
            )

        emit_notification_safely(
            db,
            user_id=current_user.id,
            notification_type=NotificationType.ACTION_ITEMS_EXTRACTED,
            title=f"{len(new_records)} action item(s) extracted",
            message=f"Extracted {len(new_records)} new action item(s) from {meeting.title}.",
            meeting_id=meeting.id,
            action_url=f"/meetings/{meeting.id}",
        )

    logger.info(
        "Action item extraction completed for meeting=%s extracted=%d created=%d skipped_duplicates=%d",
        meeting.id,
        len(extracted_output.action_items),
        len(new_records),
        skipped_duplicates,
    )

    # Return the meeting's full, cleanly ordered task list so the UI stays in sync
    refreshed_list = list_meeting_action_items(db, meeting)
    return ActionItemExtractionResponse(
        meeting_id=meeting.id,
        extracted_count=len(extracted_output.action_items),
        created_count=len(new_records),
        skipped_duplicates=skipped_duplicates,
        items=refreshed_list.items,
    )


def list_meeting_action_items(
    db: Session,
    meeting: Meeting,
) -> ActionItemListResponse:
    """Return all action items associated with an ownership-verified meeting."""
    rows = (
        db.query(ActionItem)
        .filter(
            ActionItem.meeting_id == meeting.id,
            ActionItem.user_id == meeting.user_id,
        )
        .order_by(*_default_task_ordering())
        .all()
    )

    serialized = [
        serialize_action_item(item, meeting_title=meeting.title) for item in rows
    ]
    return ActionItemListResponse(
        items=serialized,
        total=len(serialized),
        overview=_compute_overview_counts(rows),
    )


def create_manual_action_item(
    db: Session,
    current_user: User,
    payload: ActionItemCreateRequest,
) -> ActionItemResponse:
    """
    Create a manual task (`source_type="manual"`), optionally linked to an
    ownership-verified meeting. Never requires a transcript.
    """
    linked_meeting: Optional[Meeting] = None
    if payload.meeting_id is not None:
        linked_meeting = (
            db.query(Meeting)
            .filter(
                Meeting.id == payload.meeting_id,
                Meeting.user_id == current_user.id,
            )
            .first()
        )
        if linked_meeting is None:
            raise AppException(
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="MEETING_NOT_FOUND",
                message="Associated meeting not found.",
            )

    matched_user_id = resolve_assignee_user_id(payload.assignee, current_user)

    record = ActionItem(
        meeting_id=linked_meeting.id if linked_meeting is not None else None,
        user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        assignee=payload.assignee,
        assignee_user_id=matched_user_id,
        due_date=payload.due_date,
        priority=payload.priority.value,
        status=ActionItemStatus.PENDING.value,
        source_type=ActionItemSourceType.MANUAL.value,
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to create manual action item: %s", exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the new task. Please try again.",
        )

    return serialize_action_item(
        record,
        meeting_title=linked_meeting.title if linked_meeting is not None else None,
    )


def list_user_action_items(
    db: Session,
    current_user: User,
    *,
    status_filter: Optional[ActionItemStatus] = None,
    priority_filter: Optional[ActionItemPriority] = None,
    assignee_filter: Optional[str] = None,
    meeting_id: Optional[str] = None,
    due_date_filter: Optional[date] = None,
    due_before: Optional[date] = None,
    due_after: Optional[date] = None,
    overdue_only: bool = False,
    no_due_date: bool = False,
) -> ActionItemListResponse:
    """
    Retrieve the authenticated user's tasks across all meetings with optional
    filtering by status, priority, assignee, meeting, and due date.

    Always returns global `overview` totals (total, pending, in_progress,
    completed) across the user's tasks so To-Do dashboard KPI cards remain
    accurate while switching filter tabs.
    """
    # Compute user-wide status overview counts first
    all_user_rows = (
        db.query(ActionItem)
        .filter(ActionItem.user_id == current_user.id)
        .all()
    )
    overview = _compute_overview_counts(all_user_rows)

    query = (
        db.query(ActionItem)
        .options(joinedload(ActionItem.meeting))
        .filter(ActionItem.user_id == current_user.id)
    )

    if status_filter is not None:
        query = query.filter(ActionItem.status == status_filter.value)

    if priority_filter is not None:
        query = query.filter(ActionItem.priority == priority_filter.value)

    if assignee_filter is not None and assignee_filter.strip():
        needle = f"%{assignee_filter.strip()}%"
        query = query.filter(ActionItem.assignee.ilike(needle))

    if meeting_id is not None and meeting_id.strip():
        try:
            normalized_meeting_id = str(uuid.UUID(meeting_id.strip()))
        except ValueError:
            raise AppException(
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_MEETING_ID",
                message="Invalid meeting_id filter. Expected a valid UUID.",
            )
        query = query.filter(ActionItem.meeting_id == normalized_meeting_id)

    if no_due_date:
        query = query.filter(ActionItem.due_date.is_(None))
    else:
        if due_date_filter is not None:
            query = query.filter(ActionItem.due_date == due_date_filter)
        if due_before is not None:
            query = query.filter(
                ActionItem.due_date.is_not(None),
                ActionItem.due_date <= due_before,
            )
        if due_after is not None:
            query = query.filter(
                ActionItem.due_date.is_not(None),
                ActionItem.due_date >= due_after,
            )
        if overdue_only:
            today = date.today()
            query = query.filter(
                ActionItem.due_date.is_not(None),
                ActionItem.due_date < today,
                ActionItem.status != ActionItemStatus.COMPLETED.value,
            )

    filtered_rows = query.order_by(*_default_task_ordering()).all()
    serialized = [serialize_action_item(item) for item in filtered_rows]

    return ActionItemListResponse(
        items=serialized,
        total=len(serialized),
        overview=overview,
    )


def update_action_item(
    db: Session,
    action_item: ActionItem,
    current_user: User,
    payload: ActionItemUpdateRequest,
) -> ActionItemResponse:
    """
    Apply partial `PATCH` edits to an ownership-verified action item.
    Uses `payload.model_fields_set` so clients can explicitly clear optional
    fields (`assignee: null`, `due_date: null`, `description: null`).
    """
    fields = payload.model_fields_set

    if "title" in fields:
        if payload.title is None:
            raise AppException(
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_TASK_TITLE",
                message="Task title cannot be null or empty.",
            )
        action_item.title = payload.title

    if "description" in fields:
        action_item.description = payload.description

    if "assignee" in fields:
        action_item.assignee = payload.assignee
        action_item.assignee_user_id = resolve_assignee_user_id(
            payload.assignee,
            current_user,
        )

    if "due_date" in fields:
        action_item.due_date = payload.due_date

    if "priority" in fields and payload.priority is not None:
        action_item.priority = payload.priority.value

    if "status" in fields and payload.status is not None:
        action_item.status = payload.status.value

    action_item.updated_at = utc_now()

    try:
        db.commit()
        db.refresh(action_item)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to update action item %s: %s", action_item.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not update the action item. Please try again.",
        )

    return serialize_action_item(action_item)


def delete_action_item(
    db: Session,
    action_item: ActionItem,
) -> ActionItemDeleteResponse:
    """Permanently delete an ownership-verified action item."""
    task_id = action_item.id
    try:
        db.delete(action_item)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to delete action item %s: %s", task_id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not delete the action item. Please try again.",
        )

    return ActionItemDeleteResponse(
        message="Action item deleted successfully.",
        task_id=task_id,
    )
