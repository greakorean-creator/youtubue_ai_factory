"""
Phase 8.2: Content Review & Approval Console

Provides human-in-the-loop functionality:
- Candidate content queue
- Approval/rejection workflows
- Content editing with diff tracking
- Review analytics
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, and_, or_, desc, case

from src.database.connection import get_db_session
from src.database.models import (
    CandidateContent,
    ReviewLog,
    UploadQueue,
    FailureEvent,
    DecisionAuditTrail,
    SelectionDecision,
    PenaltyScore,
)


# =============================================================================
# Enums and Constants
# =============================================================================


class ContentStatus(str, Enum):
    """Content workflow statuses."""

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    UPLOADED = "uploaded"


class RejectionReason(str, Enum):
    """Standard rejection reasons."""

    LOW_QUALITY = "low_quality"
    OFF_TOPIC = "off_topic"
    INAPPROPRIATE = "inappropriate"
    DUPLICATE = "duplicate"
    POOR_HOOK = "poor_hook"
    WEAK_STRUCTURE = "weak_structure"
    TITLE_ISSUE = "title_issue"
    FACTUAL_ERROR = "factual_error"
    OTHER = "other"


class FailureRiskLevel(str, Enum):
    """Predicted failure risk levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# =============================================================================
# Data Transfer Objects
# =============================================================================


@dataclass
class ContentQueueItem:
    """Item in the content review queue."""

    id: int
    category: str

    # Content preview
    title: str
    hook_type: str
    structure_template: str
    script_preview: str  # First 200 chars

    # Scoring
    generation_score: float

    # Status
    status: str
    created_at: datetime

    # Risk assessment
    failure_risk: str
    failure_risk_factors: List[str] = field(default_factory=list)

    # Selection metadata (if available)
    selector_explanation: Optional[Dict[str, Any]] = None


@dataclass
class ContentDetails:
    """Full content details for review."""

    id: int
    category: str

    # Generated content
    title: str
    hook_type: str
    hook_text: str
    structure_template: str
    script: str
    topic: str

    # Scoring
    generation_score: float

    # Status
    status: str
    rejection_reason: Optional[str] = None

    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = None
    updated_at: datetime = None

    # Selection explanation (Phase 7)
    selector_explanation: Optional[Dict[str, Any]] = None

    # Penalties affecting this content
    structure_penalty: float = 0.0
    hook_penalty: float = 0.0

    # Risk assessment
    failure_risk: str = "low"
    failure_risk_factors: List[str] = field(default_factory=list)

    # Review history
    review_history: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ReviewAnalytics:
    """Review analytics data."""

    category: str
    period_days: int

    # Approval metrics
    total_reviewed: int = 0
    approved_count: int = 0
    rejected_count: int = 0
    edited_count: int = 0
    approval_ratio: float = 0.0

    # Rejection breakdown
    rejection_by_reason: Dict[str, int] = field(default_factory=dict)

    # Most rejected patterns
    rejected_structures: List[Dict[str, Any]] = field(default_factory=list)
    rejected_hooks: List[Dict[str, Any]] = field(default_factory=list)

    # Edit metrics
    avg_edits_before_approval: float = 0.0
    most_edited_fields: List[str] = field(default_factory=list)

    # Performance comparison
    human_modified_performance: Optional[float] = None
    original_performance: Optional[float] = None


# =============================================================================
# Review Service
# =============================================================================


class ReviewService:
    """
    Phase 8.2 Content Review Service.

    Manages human-in-the-loop review workflow.
    """

    def __init__(self, reviewer_id: Optional[str] = None):
        """
        Initialize review service.

        Args:
            reviewer_id: Identifier for the reviewing user
        """
        self.reviewer_id = reviewer_id

    def get_queue(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        **filters,
    ) -> List[ContentQueueItem]:
        """Get content review queue."""
        return get_content_queue(
            category=category,
            status=status,
            limit=limit,
            offset=offset,
            **filters,
        )

    def get_details(self, content_id: int) -> Optional[ContentDetails]:
        """Get full content details for review."""
        return get_content_details(content_id)

    def approve(
        self,
        content_id: int,
        schedule_at: Optional[datetime] = None,
        priority: int = 0,
    ) -> Dict[str, Any]:
        """Approve content for upload."""
        return approve_content(
            content_id=content_id,
            reviewer_id=self.reviewer_id,
            schedule_at=schedule_at,
            priority=priority,
        )

    def reject(
        self,
        content_id: int,
        reason: RejectionReason,
        notes: Optional[str] = None,
        create_failure_event: bool = False,
    ) -> Dict[str, Any]:
        """Reject content."""
        return reject_content(
            content_id=content_id,
            reviewer_id=self.reviewer_id,
            reason=reason,
            notes=notes,
            create_failure_event=create_failure_event,
        )

    def edit(
        self,
        content_id: int,
        changes: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Edit content."""
        return edit_content(
            content_id=content_id,
            reviewer_id=self.reviewer_id,
            changes=changes,
        )

    def get_analytics(
        self,
        category: str,
        period_days: int = 7,
    ) -> ReviewAnalytics:
        """Get review analytics."""
        return get_review_analytics(category, period_days)


# =============================================================================
# Content Queue Functions
# =============================================================================


def get_content_queue(
    category: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    structure_filter: Optional[str] = None,
    hook_filter: Optional[str] = None,
    min_score: Optional[float] = None,
    max_penalty: Optional[float] = None,
    failure_risk: Optional[str] = None,
    human_modified_only: bool = False,
) -> List[ContentQueueItem]:
    """
    Get content review queue with filters.

    Args:
        category: Filter by category
        status: Filter by status
        limit: Max items to return
        offset: Pagination offset
        structure_filter: Filter by structure template
        hook_filter: Filter by hook type
        min_score: Minimum generation score
        max_penalty: Maximum combined penalty
        failure_risk: Filter by risk level
        human_modified_only: Only show edited content

    Returns:
        List of queue items
    """
    items = []

    with get_db_session() as session:
        # Build query
        query = select(CandidateContent).order_by(desc(CandidateContent.created_at))

        # Apply filters
        conditions = []

        if category:
            conditions.append(CandidateContent.category == category)

        if status:
            conditions.append(CandidateContent.status == status)
        else:
            # Default: show items needing review
            conditions.append(
                CandidateContent.status.in_([
                    ContentStatus.DRAFT.value,
                    ContentStatus.PENDING_REVIEW.value,
                ])
            )

        if structure_filter:
            conditions.append(CandidateContent.structure_template == structure_filter)

        if hook_filter:
            conditions.append(CandidateContent.hook_type == hook_filter)

        if min_score is not None:
            conditions.append(CandidateContent.generation_score >= min_score)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.limit(limit).offset(offset)

        results = session.execute(query).scalars().all()

        for content in results:
            # Calculate failure risk
            risk, factors = _calculate_failure_risk(session, content)

            # Skip if filtering by risk and doesn't match
            if failure_risk and risk != failure_risk:
                continue

            # Get selector explanation if available
            selector_exp = _get_selector_explanation(session, content)

            items.append(ContentQueueItem(
                id=content.id,
                category=content.category,
                title=content.title or "",
                hook_type=content.hook_type or "",
                structure_template=content.structure_template or "",
                script_preview=(content.script or "")[:200],
                generation_score=content.generation_score or 0.0,
                status=content.status,
                created_at=content.created_at,
                failure_risk=risk,
                failure_risk_factors=factors,
                selector_explanation=selector_exp,
            ))

    return items


def get_content_details(content_id: int) -> Optional[ContentDetails]:
    """
    Get full content details for review.

    Args:
        content_id: Content ID

    Returns:
        ContentDetails or None if not found
    """
    with get_db_session() as session:
        content = session.execute(
            select(CandidateContent)
            .where(CandidateContent.id == content_id)
        ).scalar_one_or_none()

        if not content:
            return None

        # Calculate failure risk
        risk, factors = _calculate_failure_risk(session, content)

        # Get penalties
        structure_penalty = 0.0
        hook_penalty = 0.0

        if content.structure_template:
            penalty = session.execute(
                select(PenaltyScore)
                .where(
                    PenaltyScore.category == content.category,
                    PenaltyScore.entity_type == "structure",
                    PenaltyScore.entity_key == content.structure_template,
                )
            ).scalar_one_or_none()
            if penalty:
                structure_penalty = penalty.penalty_score

        if content.hook_type:
            penalty = session.execute(
                select(PenaltyScore)
                .where(
                    PenaltyScore.category == content.category,
                    PenaltyScore.entity_type == "hook",
                    PenaltyScore.entity_key == content.hook_type,
                )
            ).scalar_one_or_none()
            if penalty:
                hook_penalty = penalty.penalty_score

        # Get review history
        reviews = session.execute(
            select(ReviewLog)
            .where(ReviewLog.candidate_content_id == content_id)
            .order_by(desc(ReviewLog.reviewed_at))
        ).scalars().all()

        review_history = [
            {
                "action": r.action,
                "reviewer_id": r.reviewer_id,
                "rejection_reason": r.rejection_reason,
                "fields_edited": r.fields_edited,
                "reviewed_at": r.reviewed_at.isoformat(),
            }
            for r in reviews
        ]

        # Get selector explanation
        selector_exp = _get_selector_explanation(session, content)

        return ContentDetails(
            id=content.id,
            category=content.category,
            title=content.title or "",
            hook_type=content.hook_type or "",
            hook_text=content.hook_text or "",
            structure_template=content.structure_template or "",
            script=content.script or "",
            topic=content.topic or "",
            generation_score=content.generation_score or 0.0,
            status=content.status,
            rejection_reason=content.rejection_reason,
            metadata=content.content_metadata or {},
            created_at=content.created_at,
            updated_at=content.updated_at,
            selector_explanation=selector_exp,
            structure_penalty=structure_penalty,
            hook_penalty=hook_penalty,
            failure_risk=risk,
            failure_risk_factors=factors,
            review_history=review_history,
        )


def _calculate_failure_risk(session, content) -> tuple:
    """Calculate failure risk for content."""
    factors = []
    risk_score = 0

    # Check structure penalty
    if content.structure_template:
        penalty = session.execute(
            select(PenaltyScore)
            .where(
                PenaltyScore.category == content.category,
                PenaltyScore.entity_type == "structure",
                PenaltyScore.entity_key == content.structure_template,
            )
        ).scalar_one_or_none()

        if penalty and penalty.penalty_score > 0.3:
            risk_score += 2
            factors.append(f"High structure penalty ({penalty.penalty_score:.2f})")
        elif penalty and penalty.penalty_score > 0.1:
            risk_score += 1
            factors.append(f"Moderate structure penalty ({penalty.penalty_score:.2f})")

    # Check hook penalty
    if content.hook_type:
        penalty = session.execute(
            select(PenaltyScore)
            .where(
                PenaltyScore.category == content.category,
                PenaltyScore.entity_type == "hook",
                PenaltyScore.entity_key == content.hook_type,
            )
        ).scalar_one_or_none()

        if penalty and penalty.penalty_score > 0.3:
            risk_score += 2
            factors.append(f"High hook penalty ({penalty.penalty_score:.2f})")
        elif penalty and penalty.penalty_score > 0.1:
            risk_score += 1
            factors.append(f"Moderate hook penalty ({penalty.penalty_score:.2f})")

    # Check generation score
    if content.generation_score and content.generation_score < 30:
        risk_score += 2
        factors.append(f"Low generation score ({content.generation_score:.0f})")
    elif content.generation_score and content.generation_score < 50:
        risk_score += 1
        factors.append(f"Below average generation score ({content.generation_score:.0f})")

    # Determine risk level
    if risk_score >= 3:
        return FailureRiskLevel.HIGH.value, factors
    elif risk_score >= 1:
        return FailureRiskLevel.MEDIUM.value, factors
    else:
        return FailureRiskLevel.LOW.value, factors


def _get_selector_explanation(session, content) -> Optional[Dict[str, Any]]:
    """Get selector explanation for content if available."""
    # Check if content has selection metadata
    if content.content_metadata and "selector_explanation" in content.content_metadata:
        return content.content_metadata["selector_explanation"]

    # Try to find recent selection decision
    decisions = session.execute(
        select(SelectionDecision)
        .where(
            SelectionDecision.category == content.category,
            SelectionDecision.entity_key.in_([
                content.structure_template,
                content.hook_type,
            ]),
            SelectionDecision.was_selected == True,
        )
        .order_by(desc(SelectionDecision.created_at))
        .limit(2)
    ).scalars().all()

    if decisions:
        return {
            "decisions": [
                {
                    "entity_type": d.entity_type,
                    "entity_key": d.entity_key,
                    "viral_score": d.viral_score,
                    "performance_score": d.performance_score,
                    "penalty_score": d.penalty_score,
                    "final_weight": d.final_weight,
                    "decision_notes": d.decision_notes,
                }
                for d in decisions
            ]
        }

    return None


# =============================================================================
# Action Functions
# =============================================================================


def approve_content(
    content_id: int,
    reviewer_id: Optional[str] = None,
    schedule_at: Optional[datetime] = None,
    priority: int = 0,
) -> Dict[str, Any]:
    """
    Approve content for upload.

    Args:
        content_id: Content ID to approve
        reviewer_id: Reviewer identifier
        schedule_at: Optional scheduled upload time
        priority: Upload priority (higher = more urgent)

    Returns:
        Result with queue entry info
    """
    with get_db_session() as session:
        content = session.execute(
            select(CandidateContent)
            .where(CandidateContent.id == content_id)
        ).scalar_one_or_none()

        if not content:
            return {"success": False, "error": "Content not found"}

        if content.status == ContentStatus.APPROVED.value:
            return {"success": False, "error": "Content already approved"}

        # Update content status
        content.status = ContentStatus.APPROVED.value
        content.updated_at = datetime.utcnow()

        # Create review log
        review_log = ReviewLog(
            candidate_content_id=content_id,
            action="approved",
            reviewer_id=reviewer_id,
            reviewed_at=datetime.utcnow(),
        )
        session.add(review_log)

        # Add to upload queue
        queue_entry = UploadQueue(
            candidate_content_id=content_id,
            category=content.category,
            status="pending",
            priority=priority,
            scheduled_at=schedule_at,
            approved_by=reviewer_id,
            approved_at=datetime.utcnow(),
        )
        session.add(queue_entry)

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="human_review",
            category=content.category,
            reference_type="candidate_content",
            reference_id=content_id,
            action="approved",
            actor_type="human",
            actor_id=reviewer_id,
            previous_state={"status": "pending_review"},
            new_state={"status": "approved"},
            reason="Human approval",
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "content_id": content_id,
            "queue_id": queue_entry.id,
            "status": "approved",
        }


def reject_content(
    content_id: int,
    reviewer_id: Optional[str] = None,
    reason: RejectionReason = RejectionReason.OTHER,
    notes: Optional[str] = None,
    create_failure_event: bool = False,
) -> Dict[str, Any]:
    """
    Reject content.

    Args:
        content_id: Content ID to reject
        reviewer_id: Reviewer identifier
        reason: Rejection reason (enum)
        notes: Additional notes
        create_failure_event: Whether to log as failure event

    Returns:
        Result dict
    """
    with get_db_session() as session:
        content = session.execute(
            select(CandidateContent)
            .where(CandidateContent.id == content_id)
        ).scalar_one_or_none()

        if not content:
            return {"success": False, "error": "Content not found"}

        # Update content status
        content.status = ContentStatus.REJECTED.value
        content.rejection_reason = reason.value
        content.updated_at = datetime.utcnow()

        # Create review log
        failure_event_id = None
        review_log = ReviewLog(
            candidate_content_id=content_id,
            action="rejected",
            reviewer_id=reviewer_id,
            rejection_reason=reason.value,
            rejection_notes=notes,
            reviewed_at=datetime.utcnow(),
            created_failure_event=create_failure_event,
        )

        # Optionally create failure event
        if create_failure_event:
            failure_event = FailureEvent(
                video_id=f"candidate_{content_id}",  # Synthetic ID
                category=content.category,
                failure_type="HUMAN_REJECTION",
                failure_subtype=reason.value,
                severity=0.5,  # Medium severity for human rejections
                explanation=f"Rejected by reviewer: {reason.value}. {notes or ''}",
            )
            session.add(failure_event)
            session.flush()
            failure_event_id = failure_event.id
            review_log.failure_event_id = failure_event_id

        session.add(review_log)

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="human_review",
            category=content.category,
            reference_type="candidate_content",
            reference_id=content_id,
            action="rejected",
            actor_type="human",
            actor_id=reviewer_id,
            previous_state={"status": content.status},
            new_state={"status": "rejected", "reason": reason.value},
            reason=notes or reason.value,
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "content_id": content_id,
            "status": "rejected",
            "reason": reason.value,
            "failure_event_id": failure_event_id,
        }


def edit_content(
    content_id: int,
    reviewer_id: Optional[str] = None,
    changes: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Edit content fields.

    Args:
        content_id: Content ID to edit
        reviewer_id: Reviewer identifier
        changes: Dictionary of field -> new_value

    Returns:
        Result with diff
    """
    changes = changes or {}
    editable_fields = {"title", "hook_text", "script", "topic"}

    with get_db_session() as session:
        content = session.execute(
            select(CandidateContent)
            .where(CandidateContent.id == content_id)
        ).scalar_one_or_none()

        if not content:
            return {"success": False, "error": "Content not found"}

        # Track changes
        fields_edited = []
        original_values = {}
        edited_values = {}

        for field_name, new_value in changes.items():
            if field_name not in editable_fields:
                continue

            old_value = getattr(content, field_name, None)
            if old_value != new_value:
                fields_edited.append(field_name)
                original_values[field_name] = old_value
                edited_values[field_name] = new_value
                setattr(content, field_name, new_value)

        if not fields_edited:
            return {"success": True, "message": "No changes made"}

        # Mark as human-modified
        if content.content_metadata is None:
            content.content_metadata = {}
        content.content_metadata["human_modified"] = True
        content.content_metadata["modified_at"] = datetime.utcnow().isoformat()
        content.content_metadata["modified_by"] = reviewer_id

        content.updated_at = datetime.utcnow()

        # Create review log
        review_log = ReviewLog(
            candidate_content_id=content_id,
            action="edited",
            reviewer_id=reviewer_id,
            fields_edited=fields_edited,
            original_values=original_values,
            edited_values=edited_values,
            reviewed_at=datetime.utcnow(),
        )
        session.add(review_log)

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="human_review",
            category=content.category,
            reference_type="candidate_content",
            reference_id=content_id,
            action="edited",
            actor_type="human",
            actor_id=reviewer_id,
            previous_state=original_values,
            new_state=edited_values,
            reason=f"Edited fields: {', '.join(fields_edited)}",
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "content_id": content_id,
            "fields_edited": fields_edited,
            "original_values": original_values,
            "edited_values": edited_values,
        }


# =============================================================================
# Analytics Functions
# =============================================================================


def get_review_analytics(category: str, period_days: int = 7) -> ReviewAnalytics:
    """
    Get review analytics for a category.

    Args:
        category: Content category
        period_days: Analysis period

    Returns:
        ReviewAnalytics with metrics
    """
    analytics = ReviewAnalytics(category=category, period_days=period_days)
    cutoff = datetime.utcnow() - timedelta(days=period_days)

    with get_db_session() as session:
        # Review counts by action
        action_counts = session.execute(
            select(
                ReviewLog.action,
                func.count(ReviewLog.id).label("count"),
            )
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.reviewed_at >= cutoff,
            )
            .group_by(ReviewLog.action)
        ).all()

        for action, count in action_counts:
            if action == "approved":
                analytics.approved_count = count
            elif action == "rejected":
                analytics.rejected_count = count
            elif action == "edited":
                analytics.edited_count = count

        analytics.total_reviewed = analytics.approved_count + analytics.rejected_count
        if analytics.total_reviewed > 0:
            analytics.approval_ratio = analytics.approved_count / analytics.total_reviewed

        # Rejection breakdown
        rejection_breakdown = session.execute(
            select(
                ReviewLog.rejection_reason,
                func.count(ReviewLog.id).label("count"),
            )
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action == "rejected",
                ReviewLog.reviewed_at >= cutoff,
            )
            .group_by(ReviewLog.rejection_reason)
        ).all()

        analytics.rejection_by_reason = {
            r.rejection_reason or "unspecified": r.count
            for r in rejection_breakdown
        }

        # Most rejected structures
        rejected_structures = session.execute(
            select(
                CandidateContent.structure_template,
                func.count(CandidateContent.id).label("count"),
            )
            .join(ReviewLog, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action == "rejected",
                ReviewLog.reviewed_at >= cutoff,
            )
            .group_by(CandidateContent.structure_template)
            .order_by(desc("count"))
            .limit(5)
        ).all()

        analytics.rejected_structures = [
            {"structure": r.structure_template, "count": r.count}
            for r in rejected_structures
            if r.structure_template
        ]

        # Most rejected hooks
        rejected_hooks = session.execute(
            select(
                CandidateContent.hook_type,
                func.count(CandidateContent.id).label("count"),
            )
            .join(ReviewLog, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action == "rejected",
                ReviewLog.reviewed_at >= cutoff,
            )
            .group_by(CandidateContent.hook_type)
            .order_by(desc("count"))
            .limit(5)
        ).all()

        analytics.rejected_hooks = [
            {"hook_type": r.hook_type, "count": r.count}
            for r in rejected_hooks
            if r.hook_type
        ]

    return analytics
