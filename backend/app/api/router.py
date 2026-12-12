"""
Central API v1 router.

Why this file exists:
- Instead of registering every module's routes directly inside `main.py`,
  all v1 endpoints are grouped here first.
- In future phases, each business module (authentication, meetings, transcription, etc.)
  will expose its own router and be mounted in this file in one clean line.
"""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.modules.action_items.router import action_items_router
from app.modules.authentication.router import auth_router, users_router
from app.modules.intelligence.router import intelligence_router
from app.modules.meetings.router import meetings_router
from app.modules.notepad.router import notepad_router
from app.modules.notifications.router import notifications_router
from app.modules.transcription.router import transcription_router

api_router = APIRouter()

# Register Phase 1 health-check endpoint -> GET /api/v1/health
api_router.include_router(health_router)

# Register authentication & profile endpoints -> /api/v1/auth/* and /api/v1/users/*
api_router.include_router(auth_router)
api_router.include_router(users_router)

# Register Phase 3 meeting management endpoints -> /api/v1/meetings/*
api_router.include_router(meetings_router)

# Register Phase 4 transcription endpoints -> /api/v1/meetings/{meeting_id}/transcribe*
api_router.include_router(transcription_router)

# Register Phase 5 & Phase 7 AI intelligence endpoints -> /api/v1/meetings/{meeting_id}/summary* and /intelligence*
api_router.include_router(intelligence_router)

# Register Phase 6 action items & task management endpoints -> /api/v1/meetings/{id}/action-items* & /api/v1/action-items*
api_router.include_router(action_items_router)

# Register Phase 8 personal meeting notepad endpoints -> /api/v1/meetings/{meeting_id}/notes
api_router.include_router(notepad_router)

# Register Phase 9 notifications & productivity alerts -> /api/v1/notifications/*
api_router.include_router(notifications_router)

# Future phase routers will be registered here (Phases 9–11)
