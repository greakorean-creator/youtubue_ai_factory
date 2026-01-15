"""
Phase 8.3: Governance & Policy Control Panel

Provides operator controls over the system WITHOUT editing code:
- Autonomous operation toggles
- Rate limits
- Pattern freezing
- Exploration/exploitation controls
- Safety rules enforcement
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select, and_, desc

from src.database.connection import get_db_session
from src.database.models import (
    GovernanceConfig,
    FrozenPattern,
    DecisionAuditTrail,
    ReviewLog,
    UploadQueue,
    FailureEvent,
    CandidateContent,
    AutonomousSelectorConfig,
)


# =============================================================================
# Constants - Guardrail Boundaries (Non-negotiable)
# =============================================================================


# These limits CANNOT be exceeded regardless of operator settings
GUARDRAIL_LIMITS = {
    # Diversity cap: 20-50%
    "diversity_cap_min": 0.20,
    "diversity_cap_max": 0.50,

    # Minimum exposure: 2-10%
    "min_exposure_min": 0.02,
    "min_exposure_max": 0.10,

    # Penalty impact cap: 5-20%
    "penalty_impact_min": 0.05,
    "penalty_impact_max": 0.20,

    # Exploration rate: 5-25%
    "exploration_rate_min": 0.05,
    "exploration_rate_max": 0.25,
}


# Safety rules for autonomous mode
SAFETY_RULES = {
    "min_approved_videos_7d": 50,  # Minimum approved videos in 7 days
    "max_error_rate_pct": 0.20,  # Maximum 20% error rate
}


# =============================================================================
# Data Transfer Objects
# =============================================================================


@dataclass
class GovernanceStatus:
    """Current governance configuration and status."""

    category: str

    # Master switches
    autonomous_selector_enabled: bool = False
    performance_learning_enabled: bool = False
    failure_feedback_enabled: bool = False
    auto_upload_enabled: bool = False

    # Rate limits
    max_candidates_per_day: int = 50
    max_uploads_per_day: int = 10
    max_whisper_retries: int = 3
    max_gpt_retries: int = 3
    daily_cost_cap_usd: float = 50.0

    # Exploration/exploitation controls
    diversity_cap_pct: float = 0.40
    min_exposure_pct: float = 0.05
    penalty_impact_cap_pct: float = 0.15
    exploration_rate: float = 0.10

    # Safety status
    safety_check_passed: bool = True
    safety_violations: List[str] = field(default_factory=list)
    auto_fallback_active: bool = False

    # Usage today
    candidates_generated_today: int = 0
    uploads_today: int = 0
    cost_today_usd: float = 0.0

    # Timestamps
    last_updated: Optional[datetime] = None
    updated_by: Optional[str] = None


@dataclass
class SafetyCheckResult:
    """Result of safety rules check."""

    passed: bool = True
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    recommendation: str = "System operating normally"
    should_fallback: bool = False


@dataclass
class FrozenPatternInfo:
    """Information about a frozen pattern."""

    category: str
    entity_type: str
    entity_key: str
    is_frozen: bool
    freeze_reason: Optional[str]
    frozen_by: Optional[str]
    frozen_at: Optional[datetime]


# =============================================================================
# Governance Service
# =============================================================================


class GovernanceService:
    """
    Phase 8.3 Governance Service.

    Provides high-level controls over system behavior.
    """

    def __init__(self, operator_id: Optional[str] = None):
        """
        Initialize governance service.

        Args:
            operator_id: Identifier for the operator making changes
        """
        self.operator_id = operator_id

    def get_config(self, category: str) -> GovernanceStatus:
        """Get current governance configuration."""
        return get_governance_config(category)

    def update_config(
        self,
        category: str,
        updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Update governance configuration."""
        return update_governance_config(
            category=category,
            updates=updates,
            operator_id=self.operator_id,
        )

    def freeze_pattern(
        self,
        category: str,
        entity_type: str,
        entity_key: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Freeze a pattern."""
        return freeze_pattern(
            category=category,
            entity_type=entity_type,
            entity_key=entity_key,
            reason=reason,
            operator_id=self.operator_id,
        )

    def unfreeze_pattern(
        self,
        category: str,
        entity_type: str,
        entity_key: str,
    ) -> Dict[str, Any]:
        """Unfreeze a pattern."""
        return unfreeze_pattern(
            category=category,
            entity_type=entity_type,
            entity_key=entity_key,
            operator_id=self.operator_id,
        )

    def get_frozen_patterns(self, category: str) -> List[FrozenPatternInfo]:
        """Get list of frozen patterns."""
        return get_frozen_patterns(category)

    def check_safety(self, category: str) -> SafetyCheckResult:
        """Check safety rules."""
        return check_safety_rules(category)

    def toggle_autonomous_mode(
        self,
        category: str,
        enabled: bool,
        shadow_mode: bool = True,
    ) -> Dict[str, Any]:
        """Toggle autonomous selector mode."""
        return toggle_autonomous_mode(
            category=category,
            enabled=enabled,
            shadow_mode=shadow_mode,
            operator_id=self.operator_id,
        )


# =============================================================================
# Configuration Functions
# =============================================================================


def get_governance_config(category: str) -> GovernanceStatus:
    """
    Get governance configuration for a category.

    Args:
        category: Content category

    Returns:
        GovernanceStatus with all settings
    """
    status = GovernanceStatus(category=category)

    with get_db_session() as session:
        # Get config
        config = session.execute(
            select(GovernanceConfig)
            .where(GovernanceConfig.category == category)
        ).scalar_one_or_none()

        if config:
            status.autonomous_selector_enabled = config.enable_autonomous_selector
            status.performance_learning_enabled = config.enable_performance_learning
            status.failure_feedback_enabled = config.enable_failure_feedback
            status.auto_upload_enabled = config.enable_auto_upload

            status.max_candidates_per_day = config.max_candidates_per_day
            status.max_uploads_per_day = config.max_uploads_per_day
            status.max_whisper_retries = config.max_whisper_retries
            status.max_gpt_retries = config.max_gpt_retries
            status.daily_cost_cap_usd = config.daily_cost_cap_usd

            status.diversity_cap_pct = config.diversity_cap_pct
            status.min_exposure_pct = config.min_exposure_pct
            status.penalty_impact_cap_pct = config.penalty_impact_cap_pct
            status.exploration_rate = config.exploration_rate

            status.last_updated = config.updated_at
            status.updated_by = config.updated_by

        # Get today's usage
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

        status.candidates_generated_today = session.execute(
            select(func.count(CandidateContent.id))
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= today_start,
            )
        ).scalar() or 0

        status.uploads_today = session.execute(
            select(func.count(UploadQueue.id))
            .where(
                UploadQueue.category == category,
                UploadQueue.status == "uploaded",
                UploadQueue.uploaded_at >= today_start,
            )
        ).scalar() or 0

        # Check safety rules
        safety_result = check_safety_rules(category)
        status.safety_check_passed = safety_result.passed
        status.safety_violations = safety_result.violations
        status.auto_fallback_active = safety_result.should_fallback

    return status


def update_governance_config(
    category: str,
    updates: Dict[str, Any],
    operator_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Update governance configuration.

    Args:
        category: Content category
        updates: Dictionary of setting -> new_value
        operator_id: Operator making the change

    Returns:
        Result with applied changes
    """
    # Validate updates against guardrail limits
    validated_updates = _validate_governance_updates(updates)

    if validated_updates.get("errors"):
        return {
            "success": False,
            "errors": validated_updates["errors"],
        }

    with get_db_session() as session:
        config = session.execute(
            select(GovernanceConfig)
            .where(GovernanceConfig.category == category)
        ).scalar_one_or_none()

        if not config:
            # Create new config
            config = GovernanceConfig(category=category)
            session.add(config)

        # Track changes
        previous_state = {}
        new_state = {}
        applied_changes = []

        updatable_fields = {
            "enable_autonomous_selector",
            "enable_performance_learning",
            "enable_failure_feedback",
            "enable_auto_upload",
            "max_candidates_per_day",
            "max_uploads_per_day",
            "max_whisper_retries",
            "max_gpt_retries",
            "daily_cost_cap_usd",
            "diversity_cap_pct",
            "min_exposure_pct",
            "penalty_impact_cap_pct",
            "exploration_rate",
        }

        for field_name, new_value in validated_updates.get("validated", {}).items():
            if field_name not in updatable_fields:
                continue

            old_value = getattr(config, field_name, None)
            if old_value != new_value:
                previous_state[field_name] = old_value
                new_state[field_name] = new_value
                setattr(config, field_name, new_value)
                applied_changes.append(field_name)

        if applied_changes:
            config.updated_at = datetime.utcnow()
            config.updated_by = operator_id

            # Create audit trail
            audit = DecisionAuditTrail(
                decision_type="governance_change",
                category=category,
                reference_type="governance_config",
                reference_id=config.id,
                action="config_updated",
                actor_type="human",
                actor_id=operator_id,
                previous_state=previous_state,
                new_state=new_state,
                reason=f"Updated fields: {', '.join(applied_changes)}",
            )
            session.add(audit)

            session.commit()

        return {
            "success": True,
            "applied_changes": applied_changes,
            "previous_state": previous_state,
            "new_state": new_state,
        }


def _validate_governance_updates(updates: Dict[str, Any]) -> Dict[str, Any]:
    """Validate governance updates against guardrail limits."""
    errors = []
    validated = {}

    for key, value in updates.items():
        # Validate numeric bounds
        if key == "diversity_cap_pct":
            if not GUARDRAIL_LIMITS["diversity_cap_min"] <= value <= GUARDRAIL_LIMITS["diversity_cap_max"]:
                errors.append(
                    f"diversity_cap_pct must be between "
                    f"{GUARDRAIL_LIMITS['diversity_cap_min']} and {GUARDRAIL_LIMITS['diversity_cap_max']}"
                )
            else:
                validated[key] = value

        elif key == "min_exposure_pct":
            if not GUARDRAIL_LIMITS["min_exposure_min"] <= value <= GUARDRAIL_LIMITS["min_exposure_max"]:
                errors.append(
                    f"min_exposure_pct must be between "
                    f"{GUARDRAIL_LIMITS['min_exposure_min']} and {GUARDRAIL_LIMITS['min_exposure_max']}"
                )
            else:
                validated[key] = value

        elif key == "penalty_impact_cap_pct":
            if not GUARDRAIL_LIMITS["penalty_impact_min"] <= value <= GUARDRAIL_LIMITS["penalty_impact_max"]:
                errors.append(
                    f"penalty_impact_cap_pct must be between "
                    f"{GUARDRAIL_LIMITS['penalty_impact_min']} and {GUARDRAIL_LIMITS['penalty_impact_max']}"
                )
            else:
                validated[key] = value

        elif key == "exploration_rate":
            if not GUARDRAIL_LIMITS["exploration_rate_min"] <= value <= GUARDRAIL_LIMITS["exploration_rate_max"]:
                errors.append(
                    f"exploration_rate must be between "
                    f"{GUARDRAIL_LIMITS['exploration_rate_min']} and {GUARDRAIL_LIMITS['exploration_rate_max']}"
                )
            else:
                validated[key] = value

        else:
            # Pass through other values
            validated[key] = value

    return {"validated": validated, "errors": errors}


# =============================================================================
# Pattern Freezing Functions
# =============================================================================


def freeze_pattern(
    category: str,
    entity_type: str,
    entity_key: str,
    reason: Optional[str] = None,
    operator_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Freeze a pattern.

    Frozen patterns remain available but their selector weight
    is reduced to minimum exposure only.

    Args:
        category: Content category
        entity_type: "structure", "hook", or "title"
        entity_key: Pattern identifier
        reason: Reason for freezing
        operator_id: Operator making the change

    Returns:
        Result dict
    """
    if entity_type not in ("structure", "hook", "title"):
        return {"success": False, "error": "Invalid entity_type"}

    with get_db_session() as session:
        # Check if already frozen
        existing = session.execute(
            select(FrozenPattern)
            .where(
                FrozenPattern.category == category,
                FrozenPattern.entity_type == entity_type,
                FrozenPattern.entity_key == entity_key,
            )
        ).scalar_one_or_none()

        if existing:
            if existing.is_frozen:
                return {"success": False, "error": "Pattern already frozen"}
            else:
                # Re-freeze
                existing.is_frozen = True
                existing.freeze_reason = reason
                existing.frozen_by = operator_id
                existing.frozen_at = datetime.utcnow()
                existing.unfrozen_by = None
                existing.unfrozen_at = None
        else:
            # Create new freeze record
            frozen = FrozenPattern(
                category=category,
                entity_type=entity_type,
                entity_key=entity_key,
                is_frozen=True,
                freeze_reason=reason,
                frozen_by=operator_id,
                frozen_at=datetime.utcnow(),
            )
            session.add(frozen)

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="pattern_freeze",
            category=category,
            action="frozen",
            actor_type="human",
            actor_id=operator_id,
            new_state={
                "entity_type": entity_type,
                "entity_key": entity_key,
                "is_frozen": True,
            },
            reason=reason,
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "category": category,
            "entity_type": entity_type,
            "entity_key": entity_key,
            "status": "frozen",
        }


def unfreeze_pattern(
    category: str,
    entity_type: str,
    entity_key: str,
    operator_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Unfreeze a pattern.

    Args:
        category: Content category
        entity_type: "structure", "hook", or "title"
        entity_key: Pattern identifier
        operator_id: Operator making the change

    Returns:
        Result dict
    """
    with get_db_session() as session:
        existing = session.execute(
            select(FrozenPattern)
            .where(
                FrozenPattern.category == category,
                FrozenPattern.entity_type == entity_type,
                FrozenPattern.entity_key == entity_key,
            )
        ).scalar_one_or_none()

        if not existing:
            return {"success": False, "error": "Pattern not found"}

        if not existing.is_frozen:
            return {"success": False, "error": "Pattern not frozen"}

        existing.is_frozen = False
        existing.unfrozen_by = operator_id
        existing.unfrozen_at = datetime.utcnow()

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="pattern_freeze",
            category=category,
            action="unfrozen",
            actor_type="human",
            actor_id=operator_id,
            previous_state={
                "entity_type": entity_type,
                "entity_key": entity_key,
                "is_frozen": True,
            },
            new_state={
                "entity_type": entity_type,
                "entity_key": entity_key,
                "is_frozen": False,
            },
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "category": category,
            "entity_type": entity_type,
            "entity_key": entity_key,
            "status": "unfrozen",
        }


def get_frozen_patterns(category: str) -> List[FrozenPatternInfo]:
    """
    Get list of frozen patterns.

    Args:
        category: Content category

    Returns:
        List of frozen pattern info
    """
    with get_db_session() as session:
        patterns = session.execute(
            select(FrozenPattern)
            .where(
                FrozenPattern.category == category,
                FrozenPattern.is_frozen == True,
            )
            .order_by(FrozenPattern.frozen_at.desc())
        ).scalars().all()

        return [
            FrozenPatternInfo(
                category=p.category,
                entity_type=p.entity_type,
                entity_key=p.entity_key,
                is_frozen=p.is_frozen,
                freeze_reason=p.freeze_reason,
                frozen_by=p.frozen_by,
                frozen_at=p.frozen_at,
            )
            for p in patterns
        ]


def is_pattern_frozen(
    category: str,
    entity_type: str,
    entity_key: str,
) -> bool:
    """Check if a pattern is frozen."""
    with get_db_session() as session:
        result = session.execute(
            select(FrozenPattern.is_frozen)
            .where(
                FrozenPattern.category == category,
                FrozenPattern.entity_type == entity_type,
                FrozenPattern.entity_key == entity_key,
            )
        ).scalar_one_or_none()

        return result is True


# =============================================================================
# Safety Rules Functions
# =============================================================================


def check_safety_rules(category: str) -> SafetyCheckResult:
    """
    Check if safety rules are satisfied for autonomous mode.

    Rules:
    1. Minimum 50 approved videos in last 7 days
    2. Error rate below 20%

    Args:
        category: Content category

    Returns:
        SafetyCheckResult with status and details
    """
    result = SafetyCheckResult()
    cutoff_7d = datetime.utcnow() - timedelta(days=7)

    with get_db_session() as session:
        # Rule 1: Check approved videos in last 7 days
        approved_count = session.execute(
            select(func.count(ReviewLog.id))
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action == "approved",
                ReviewLog.reviewed_at >= cutoff_7d,
            )
        ).scalar() or 0

        result.metrics["approved_videos_7d"] = approved_count
        result.metrics["min_required"] = SAFETY_RULES["min_approved_videos_7d"]

        if approved_count < SAFETY_RULES["min_approved_videos_7d"]:
            result.passed = False
            result.violations.append(
                f"Insufficient approved videos: {approved_count} < {SAFETY_RULES['min_approved_videos_7d']}"
            )

        # Rule 2: Check error rate
        total_reviewed = session.execute(
            select(func.count(ReviewLog.id))
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action.in_(["approved", "rejected"]),
                ReviewLog.reviewed_at >= cutoff_7d,
            )
        ).scalar() or 0

        rejected_count = session.execute(
            select(func.count(ReviewLog.id))
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.action == "rejected",
                ReviewLog.reviewed_at >= cutoff_7d,
            )
        ).scalar() or 0

        error_rate = rejected_count / total_reviewed if total_reviewed > 0 else 0.0
        result.metrics["error_rate"] = error_rate
        result.metrics["max_allowed"] = SAFETY_RULES["max_error_rate_pct"]
        result.metrics["total_reviewed"] = total_reviewed
        result.metrics["rejected_count"] = rejected_count

        if error_rate > SAFETY_RULES["max_error_rate_pct"]:
            result.passed = False
            result.violations.append(
                f"Error rate too high: {error_rate:.1%} > {SAFETY_RULES['max_error_rate_pct']:.0%}"
            )

        # Determine recommendation
        if result.passed:
            result.recommendation = "System meets safety requirements for autonomous mode"
        else:
            result.should_fallback = True
            result.recommendation = (
                "Safety rules violated - recommend fallback to shadow mode. "
                f"Violations: {'; '.join(result.violations)}"
            )

    return result


def enforce_safety_fallback(category: str) -> Dict[str, Any]:
    """
    Enforce fallback to shadow mode if safety rules are violated.

    This is called automatically when safety checks fail.

    Args:
        category: Content category

    Returns:
        Result dict
    """
    safety_result = check_safety_rules(category)

    if safety_result.passed:
        return {"success": True, "message": "Safety rules passed, no fallback needed"}

    with get_db_session() as session:
        # Check current config
        config = session.execute(
            select(GovernanceConfig)
            .where(GovernanceConfig.category == category)
        ).scalar_one_or_none()

        if not config:
            return {"success": True, "message": "No config found, already in safe state"}

        if not config.enable_autonomous_selector:
            return {"success": True, "message": "Autonomous selector already disabled"}

        # Check if auto-fallback is enabled
        if not config.auto_fallback_to_shadow:
            return {
                "success": False,
                "message": "Auto-fallback disabled by operator",
                "violations": safety_result.violations,
            }

        # Disable autonomous mode
        previous_state = {
            "enable_autonomous_selector": config.enable_autonomous_selector,
        }

        config.enable_autonomous_selector = False
        config.updated_at = datetime.utcnow()
        config.updated_by = "system_safety"

        # Also update autonomous selector config
        selector_config = session.execute(
            select(AutonomousSelectorConfig)
            .where(AutonomousSelectorConfig.category == category)
        ).scalar_one_or_none()

        if selector_config:
            selector_config.enable_autonomous_selector = False
            selector_config.shadow_mode = True
            selector_config.updated_at = datetime.utcnow()

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="auto_fallback",
            category=category,
            action="safety_fallback",
            actor_type="system",
            actor_id="safety_monitor",
            previous_state=previous_state,
            new_state={"enable_autonomous_selector": False},
            reason=f"Safety violations: {'; '.join(safety_result.violations)}",
            explanation_json=safety_result.metrics,
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "message": "Automatic fallback to shadow mode triggered",
            "violations": safety_result.violations,
            "previous_state": previous_state,
        }


# =============================================================================
# Toggle Functions
# =============================================================================


def toggle_autonomous_mode(
    category: str,
    enabled: bool,
    shadow_mode: bool = True,
    operator_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Toggle autonomous selector mode.

    Args:
        category: Content category
        enabled: Whether to enable autonomous selector
        shadow_mode: Whether to run in shadow mode
        operator_id: Operator making the change

    Returns:
        Result dict
    """
    # If enabling, check safety rules first
    if enabled and not shadow_mode:
        safety_result = check_safety_rules(category)
        if not safety_result.passed:
            return {
                "success": False,
                "error": "Safety rules not satisfied for autonomous mode",
                "violations": safety_result.violations,
                "recommendation": "Enable shadow mode first or address violations",
            }

    with get_db_session() as session:
        # Update governance config
        gov_config = session.execute(
            select(GovernanceConfig)
            .where(GovernanceConfig.category == category)
        ).scalar_one_or_none()

        if not gov_config:
            gov_config = GovernanceConfig(category=category)
            session.add(gov_config)

        previous_enabled = gov_config.enable_autonomous_selector
        gov_config.enable_autonomous_selector = enabled
        gov_config.updated_at = datetime.utcnow()
        gov_config.updated_by = operator_id

        # Update selector config
        selector_config = session.execute(
            select(AutonomousSelectorConfig)
            .where(AutonomousSelectorConfig.category == category)
        ).scalar_one_or_none()

        if not selector_config:
            selector_config = AutonomousSelectorConfig(category=category)
            session.add(selector_config)

        selector_config.enable_autonomous_selector = enabled
        selector_config.shadow_mode = shadow_mode
        selector_config.updated_at = datetime.utcnow()

        # Create audit trail
        audit = DecisionAuditTrail(
            decision_type="governance_change",
            category=category,
            action="toggle_autonomous",
            actor_type="human",
            actor_id=operator_id,
            previous_state={"enabled": previous_enabled},
            new_state={"enabled": enabled, "shadow_mode": shadow_mode},
            reason=f"Autonomous mode {'enabled' if enabled else 'disabled'}",
        )
        session.add(audit)

        session.commit()

        return {
            "success": True,
            "category": category,
            "autonomous_enabled": enabled,
            "shadow_mode": shadow_mode,
            "message": f"Autonomous selector {'enabled' if enabled else 'disabled'}"
                       + (f" in {'shadow' if shadow_mode else 'autonomous'} mode" if enabled else ""),
        }
