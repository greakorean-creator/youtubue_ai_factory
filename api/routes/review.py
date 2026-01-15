"""
Phase 8.2: Review API Routes

Provides endpoints for content review workflows:
- Content queue with filters
- Approval/rejection actions
- Content editing
- Review analytics
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, HTTPException, Header
from pydantic import BaseModel, Field

from core.ops.review import (
    ReviewService,
    ContentQueueItem,
    ContentDetails,
    ReviewAnalytics,
    RejectionReason,
    ContentStatus,
)


router = APIRouter()


# =============================================================================
# Request/Response Models
# =============================================================================


class ContentQueueResponse(BaseModel):
    """Content queue response."""

    items: List[Dict[str, Any]]
    total: int
    limit: int
    offset: int

    class Config:
        """Pydantic config."""
        from_attributes = True


class ContentDetailsResponse(BaseModel):
    """Content details response."""

    id: int
    category: str
    title: str
    hook_type: str
    hook_text: str
    structure_template: str
    script: str
    topic: str
    generation_score: float
    status: str
    rejection_reason: Optional[str] = None
    metadata: Dict[str, Any]
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    selector_explanation: Optional[Dict[str, Any]] = None
    structure_penalty: float
    hook_penalty: float
    failure_risk: str
    failure_risk_factors: List[str]
    review_history: List[Dict[str, Any]]

    class Config:
        """Pydantic config."""
        from_attributes = True


class ApproveRequest(BaseModel):
    """Approval request body."""

    schedule_at: Optional[datetime] = Field(None, description="Optional scheduled upload time")
    priority: int = Field(0, ge=0, le=100, description="Upload priority (higher = more urgent)")


class RejectRequest(BaseModel):
    """Rejection request body."""

    reason: str = Field(..., description="Rejection reason code")
    notes: Optional[str] = Field(None, description="Additional notes")
    create_failure_event: bool = Field(
        False,
        description="Whether to log as failure event for learning"
    )


class EditRequest(BaseModel):
    """Edit request body."""

    title: Optional[str] = None
    hook_text: Optional[str] = None
    script: Optional[str] = None
    topic: Optional[str] = None


class ActionResponse(BaseModel):
    """Response for approval/rejection/edit actions."""

    success: bool
    content_id: int
    message: Optional[str] = None
    error: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


class AnalyticsResponse(BaseModel):
    """Review analytics response."""

    category: str
    period_days: int
    total_reviewed: int
    approved_count: int
    rejected_count: int
    edited_count: int
    approval_ratio: float
    rejection_by_reason: Dict[str, int]
    rejected_structures: List[Dict[str, Any]]
    rejected_hooks: List[Dict[str, Any]]
    avg_edits_before_approval: float
    most_edited_fields: List[str]
    human_modified_performance: Optional[float] = None
    original_performance: Optional[float] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


# =============================================================================
# Endpoints
# =============================================================================


@router.get(
    "/queue",
    response_model=ContentQueueResponse,
    summary="Get content queue",
    description="Get content awaiting review with optional filters.",
)
async def get_content_queue(
    category: Optional[str] = Query(None, description="Filter by category"),
    status: Optional[str] = Query(None, description="Filter by status"),
    structure: Optional[str] = Query(None, description="Filter by structure template"),
    hook: Optional[str] = Query(None, description="Filter by hook type"),
    min_score: Optional[float] = Query(None, ge=0, le=100, description="Minimum generation score"),
    failure_risk: Optional[str] = Query(None, description="Filter by risk level (low/medium/high)"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Get content review queue."""
    service = ReviewService()
    items = service.get_queue(
        category=category,
        status=status,
        limit=limit,
        offset=offset,
        structure_filter=structure,
        hook_filter=hook,
        min_score=min_score,
        failure_risk=failure_risk,
    )

    return ContentQueueResponse(
        items=[_queue_item_to_dict(item) for item in items],
        total=len(items),
        limit=limit,
        offset=offset,
    )


@router.get(
    "/content/{content_id}",
    response_model=ContentDetailsResponse,
    summary="Get content details",
    description="Get full content details for review.",
)
async def get_content_details(content_id: int):
    """Get content details by ID."""
    service = ReviewService()
    details = service.get_details(content_id)

    if not details:
        raise HTTPException(status_code=404, detail="Content not found")

    return ContentDetailsResponse(**_details_to_dict(details))


@router.post(
    "/content/{content_id}/approve",
    response_model=ActionResponse,
    summary="Approve content",
    description="Approve content for upload.",
)
async def approve_content(
    content_id: int,
    request: ApproveRequest,
    x_reviewer_id: Optional[str] = Header(None, description="Reviewer identifier"),
):
    """Approve content for upload."""
    service = ReviewService(reviewer_id=x_reviewer_id)
    result = service.approve(
        content_id=content_id,
        schedule_at=request.schedule_at,
        priority=request.priority,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Approval failed"))

    return ActionResponse(
        success=True,
        content_id=content_id,
        message="Content approved and added to upload queue",
        details=result,
    )


@router.post(
    "/content/{content_id}/reject",
    response_model=ActionResponse,
    summary="Reject content",
    description="Reject content with reason.",
)
async def reject_content(
    content_id: int,
    request: RejectRequest,
    x_reviewer_id: Optional[str] = Header(None, description="Reviewer identifier"),
):
    """Reject content."""
    # Validate rejection reason
    try:
        reason = RejectionReason(request.reason)
    except ValueError:
        valid_reasons = [r.value for r in RejectionReason]
        raise HTTPException(
            status_code=400,
            detail=f"Invalid rejection reason. Valid values: {valid_reasons}"
        )

    service = ReviewService(reviewer_id=x_reviewer_id)
    result = service.reject(
        content_id=content_id,
        reason=reason,
        notes=request.notes,
        create_failure_event=request.create_failure_event,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Rejection failed"))

    return ActionResponse(
        success=True,
        content_id=content_id,
        message=f"Content rejected: {reason.value}",
        details=result,
    )


@router.post(
    "/content/{content_id}/edit",
    response_model=ActionResponse,
    summary="Edit content",
    description="Edit content fields.",
)
async def edit_content(
    content_id: int,
    request: EditRequest,
    x_reviewer_id: Optional[str] = Header(None, description="Reviewer identifier"),
):
    """Edit content."""
    changes = {}
    if request.title is not None:
        changes["title"] = request.title
    if request.hook_text is not None:
        changes["hook_text"] = request.hook_text
    if request.script is not None:
        changes["script"] = request.script
    if request.topic is not None:
        changes["topic"] = request.topic

    if not changes:
        raise HTTPException(status_code=400, detail="No changes provided")

    service = ReviewService(reviewer_id=x_reviewer_id)
    result = service.edit(content_id=content_id, changes=changes)

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Edit failed"))

    return ActionResponse(
        success=True,
        content_id=content_id,
        message=f"Content edited: {', '.join(result.get('fields_edited', []))}",
        details=result,
    )


@router.get(
    "/analytics/{category}",
    response_model=AnalyticsResponse,
    summary="Get review analytics",
    description="Get review analytics for a category.",
)
async def get_review_analytics(
    category: str,
    period_days: int = Query(7, ge=1, le=90),
):
    """Get review analytics."""
    service = ReviewService()
    analytics = service.get_analytics(category, period_days)

    return AnalyticsResponse(**_analytics_to_dict(analytics))


@router.get(
    "/rejection-reasons",
    summary="Get rejection reasons",
    description="Get list of valid rejection reason codes.",
)
async def get_rejection_reasons():
    """Get valid rejection reasons."""
    return {
        "reasons": [
            {"code": r.value, "name": r.name}
            for r in RejectionReason
        ]
    }


@router.get(
    "/content-statuses",
    summary="Get content statuses",
    description="Get list of valid content status codes.",
)
async def get_content_statuses():
    """Get valid content statuses."""
    return {
        "statuses": [
            {"code": s.value, "name": s.name}
            for s in ContentStatus
        ]
    }


# =============================================================================
# Helper Functions
# =============================================================================


def _queue_item_to_dict(item: ContentQueueItem) -> Dict[str, Any]:
    """Convert ContentQueueItem to dict."""
    return {
        "id": item.id,
        "category": item.category,
        "title": item.title,
        "hook_type": item.hook_type,
        "structure_template": item.structure_template,
        "script_preview": item.script_preview,
        "generation_score": item.generation_score,
        "status": item.status,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "failure_risk": item.failure_risk,
        "failure_risk_factors": item.failure_risk_factors,
        "selector_explanation": item.selector_explanation,
    }


def _details_to_dict(details: ContentDetails) -> Dict[str, Any]:
    """Convert ContentDetails to dict."""
    return {
        "id": details.id,
        "category": details.category,
        "title": details.title,
        "hook_type": details.hook_type,
        "hook_text": details.hook_text,
        "structure_template": details.structure_template,
        "script": details.script,
        "topic": details.topic,
        "generation_score": details.generation_score,
        "status": details.status,
        "rejection_reason": details.rejection_reason,
        "metadata": details.metadata,
        "created_at": details.created_at.isoformat() if details.created_at else None,
        "updated_at": details.updated_at.isoformat() if details.updated_at else None,
        "selector_explanation": details.selector_explanation,
        "structure_penalty": details.structure_penalty,
        "hook_penalty": details.hook_penalty,
        "failure_risk": details.failure_risk,
        "failure_risk_factors": details.failure_risk_factors,
        "review_history": details.review_history,
    }


def _analytics_to_dict(analytics: ReviewAnalytics) -> Dict[str, Any]:
    """Convert ReviewAnalytics to dict."""
    return {
        "category": analytics.category,
        "period_days": analytics.period_days,
        "total_reviewed": analytics.total_reviewed,
        "approved_count": analytics.approved_count,
        "rejected_count": analytics.rejected_count,
        "edited_count": analytics.edited_count,
        "approval_ratio": analytics.approval_ratio,
        "rejection_by_reason": analytics.rejection_by_reason,
        "rejected_structures": analytics.rejected_structures,
        "rejected_hooks": analytics.rejected_hooks,
        "avg_edits_before_approval": analytics.avg_edits_before_approval,
        "most_edited_fields": analytics.most_edited_fields,
        "human_modified_performance": analytics.human_modified_performance,
        "original_performance": analytics.original_performance,
    }
