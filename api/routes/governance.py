"""
Phase 8.3: Governance API Routes

Provides endpoints for system governance:
- Configuration management
- Pattern freezing
- Safety rules
- Autonomous mode control
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, HTTPException, Header
from pydantic import BaseModel, Field

from core.ops.governance import (
    GovernanceService,
    GovernanceStatus,
    SafetyCheckResult,
    FrozenPatternInfo,
    GUARDRAIL_LIMITS,
    SAFETY_RULES,
)


router = APIRouter()


# =============================================================================
# Request/Response Models
# =============================================================================


class GovernanceStatusResponse(BaseModel):
    """Governance status response."""

    category: str

    # Master switches
    autonomous_selector_enabled: bool
    performance_learning_enabled: bool
    failure_feedback_enabled: bool
    auto_upload_enabled: bool

    # Rate limits
    max_candidates_per_day: int
    max_uploads_per_day: int
    max_whisper_retries: int
    max_gpt_retries: int
    daily_cost_cap_usd: float

    # Exploration controls
    diversity_cap_pct: float
    min_exposure_pct: float
    penalty_impact_cap_pct: float
    exploration_rate: float

    # Safety status
    safety_check_passed: bool
    safety_violations: List[str]
    auto_fallback_active: bool

    # Usage
    candidates_generated_today: int
    uploads_today: int
    cost_today_usd: float

    # Metadata
    last_updated: Optional[str] = None
    updated_by: Optional[str] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


class UpdateConfigRequest(BaseModel):
    """Configuration update request."""

    # Master switches
    enable_autonomous_selector: Optional[bool] = None
    enable_performance_learning: Optional[bool] = None
    enable_failure_feedback: Optional[bool] = None
    enable_auto_upload: Optional[bool] = None

    # Rate limits
    max_candidates_per_day: Optional[int] = Field(None, ge=1, le=500)
    max_uploads_per_day: Optional[int] = Field(None, ge=1, le=100)
    max_whisper_retries: Optional[int] = Field(None, ge=1, le=10)
    max_gpt_retries: Optional[int] = Field(None, ge=1, le=10)
    daily_cost_cap_usd: Optional[float] = Field(None, ge=1, le=1000)

    # Exploration controls (bounded by guardrails)
    diversity_cap_pct: Optional[float] = Field(
        None,
        ge=GUARDRAIL_LIMITS["diversity_cap_min"],
        le=GUARDRAIL_LIMITS["diversity_cap_max"],
        description=f"Max dominance allowed ({GUARDRAIL_LIMITS['diversity_cap_min']}-{GUARDRAIL_LIMITS['diversity_cap_max']})"
    )
    min_exposure_pct: Optional[float] = Field(
        None,
        ge=GUARDRAIL_LIMITS["min_exposure_min"],
        le=GUARDRAIL_LIMITS["min_exposure_max"],
        description=f"Min exposure guarantee ({GUARDRAIL_LIMITS['min_exposure_min']}-{GUARDRAIL_LIMITS['min_exposure_max']})"
    )
    penalty_impact_cap_pct: Optional[float] = Field(
        None,
        ge=GUARDRAIL_LIMITS["penalty_impact_min"],
        le=GUARDRAIL_LIMITS["penalty_impact_max"],
        description=f"Max penalty effect ({GUARDRAIL_LIMITS['penalty_impact_min']}-{GUARDRAIL_LIMITS['penalty_impact_max']})"
    )
    exploration_rate: Optional[float] = Field(
        None,
        ge=GUARDRAIL_LIMITS["exploration_rate_min"],
        le=GUARDRAIL_LIMITS["exploration_rate_max"],
        description=f"Exploration rate ({GUARDRAIL_LIMITS['exploration_rate_min']}-{GUARDRAIL_LIMITS['exploration_rate_max']})"
    )


class UpdateConfigResponse(BaseModel):
    """Configuration update response."""

    success: bool
    applied_changes: List[str]
    previous_state: Dict[str, Any]
    new_state: Dict[str, Any]
    errors: Optional[List[str]] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


class FreezePatternRequest(BaseModel):
    """Pattern freeze request."""

    entity_type: str = Field(..., description="Type: structure, hook, or title")
    entity_key: str = Field(..., description="Pattern identifier")
    reason: Optional[str] = Field(None, description="Reason for freezing")


class FrozenPatternResponse(BaseModel):
    """Frozen pattern response."""

    category: str
    entity_type: str
    entity_key: str
    is_frozen: bool
    freeze_reason: Optional[str] = None
    frozen_by: Optional[str] = None
    frozen_at: Optional[str] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


class SafetyCheckResponse(BaseModel):
    """Safety check response."""

    passed: bool
    violations: List[str]
    metrics: Dict[str, Any]
    recommendation: str
    should_fallback: bool

    class Config:
        """Pydantic config."""
        from_attributes = True


class ToggleAutonomousRequest(BaseModel):
    """Toggle autonomous mode request."""

    enabled: bool = Field(..., description="Enable or disable autonomous mode")
    shadow_mode: bool = Field(True, description="Run in shadow mode (compute but don't apply)")


class ToggleResponse(BaseModel):
    """Toggle response."""

    success: bool
    category: str
    autonomous_enabled: bool
    shadow_mode: bool
    message: str
    error: Optional[str] = None
    violations: Optional[List[str]] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


# =============================================================================
# Endpoints
# =============================================================================


@router.get(
    "/{category}",
    response_model=GovernanceStatusResponse,
    summary="Get governance status",
    description="Get current governance configuration and status.",
)
async def get_governance_status(category: str):
    """Get governance status for a category."""
    service = GovernanceService()
    status = service.get_config(category)
    return GovernanceStatusResponse(**_status_to_dict(status))


@router.patch(
    "/{category}",
    response_model=UpdateConfigResponse,
    summary="Update governance config",
    description="Update governance configuration. Guardrail limits are enforced.",
)
async def update_governance_config(
    category: str,
    request: UpdateConfigRequest,
    x_operator_id: Optional[str] = Header(None, description="Operator identifier"),
):
    """Update governance configuration."""
    # Build updates dict from request
    updates = {}
    for field_name, value in request.model_dump().items():
        if value is not None:
            updates[field_name] = value

    if not updates:
        raise HTTPException(status_code=400, detail="No updates provided")

    service = GovernanceService(operator_id=x_operator_id)
    result = service.update_config(category, updates)

    if not result.get("success"):
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Configuration update failed",
                "errors": result.get("errors", []),
            }
        )

    return UpdateConfigResponse(**result)


@router.get(
    "/{category}/safety",
    response_model=SafetyCheckResponse,
    summary="Check safety rules",
    description="Check if safety rules are satisfied for autonomous mode.",
)
async def check_safety_rules(category: str):
    """Check safety rules."""
    service = GovernanceService()
    result = service.check_safety(category)
    return SafetyCheckResponse(**_safety_to_dict(result))


@router.post(
    "/{category}/autonomous",
    response_model=ToggleResponse,
    summary="Toggle autonomous mode",
    description="Enable or disable autonomous selector mode.",
)
async def toggle_autonomous_mode(
    category: str,
    request: ToggleAutonomousRequest,
    x_operator_id: Optional[str] = Header(None, description="Operator identifier"),
):
    """Toggle autonomous mode."""
    service = GovernanceService(operator_id=x_operator_id)
    result = service.toggle_autonomous_mode(
        category=category,
        enabled=request.enabled,
        shadow_mode=request.shadow_mode,
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=400,
            detail={
                "message": result.get("error", "Toggle failed"),
                "violations": result.get("violations", []),
                "recommendation": result.get("recommendation"),
            }
        )

    return ToggleResponse(**result)


@router.get(
    "/{category}/frozen-patterns",
    response_model=List[FrozenPatternResponse],
    summary="Get frozen patterns",
    description="Get list of frozen patterns for a category.",
)
async def get_frozen_patterns(category: str):
    """Get frozen patterns."""
    service = GovernanceService()
    patterns = service.get_frozen_patterns(category)
    return [_frozen_to_dict(p) for p in patterns]


@router.post(
    "/{category}/freeze",
    response_model=Dict[str, Any],
    summary="Freeze pattern",
    description="Freeze a pattern. Frozen patterns have minimum exposure weight.",
)
async def freeze_pattern(
    category: str,
    request: FreezePatternRequest,
    x_operator_id: Optional[str] = Header(None, description="Operator identifier"),
):
    """Freeze a pattern."""
    if request.entity_type not in ("structure", "hook", "title"):
        raise HTTPException(
            status_code=400,
            detail="entity_type must be 'structure', 'hook', or 'title'"
        )

    service = GovernanceService(operator_id=x_operator_id)
    result = service.freeze_pattern(
        category=category,
        entity_type=request.entity_type,
        entity_key=request.entity_key,
        reason=request.reason,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Freeze failed"))

    return result


@router.post(
    "/{category}/unfreeze",
    response_model=Dict[str, Any],
    summary="Unfreeze pattern",
    description="Unfreeze a previously frozen pattern.",
)
async def unfreeze_pattern(
    category: str,
    request: FreezePatternRequest,
    x_operator_id: Optional[str] = Header(None, description="Operator identifier"),
):
    """Unfreeze a pattern."""
    service = GovernanceService(operator_id=x_operator_id)
    result = service.unfreeze_pattern(
        category=category,
        entity_type=request.entity_type,
        entity_key=request.entity_key,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Unfreeze failed"))

    return result


@router.get(
    "/guardrail-limits",
    summary="Get guardrail limits",
    description="Get the non-negotiable guardrail limits.",
)
async def get_guardrail_limits():
    """Get guardrail limits."""
    return {
        "limits": GUARDRAIL_LIMITS,
        "description": {
            "diversity_cap": f"Max dominance allowed: {GUARDRAIL_LIMITS['diversity_cap_min']:.0%}-{GUARDRAIL_LIMITS['diversity_cap_max']:.0%}",
            "min_exposure": f"Min exposure guarantee: {GUARDRAIL_LIMITS['min_exposure_min']:.0%}-{GUARDRAIL_LIMITS['min_exposure_max']:.0%}",
            "penalty_impact": f"Max penalty effect: {GUARDRAIL_LIMITS['penalty_impact_min']:.0%}-{GUARDRAIL_LIMITS['penalty_impact_max']:.0%}",
            "exploration_rate": f"Exploration rate: {GUARDRAIL_LIMITS['exploration_rate_min']:.0%}-{GUARDRAIL_LIMITS['exploration_rate_max']:.0%}",
        },
        "note": "These limits CANNOT be exceeded regardless of operator settings.",
    }


@router.get(
    "/safety-rules",
    summary="Get safety rules",
    description="Get the safety rules for autonomous mode.",
)
async def get_safety_rules():
    """Get safety rules."""
    return {
        "rules": SAFETY_RULES,
        "description": {
            "min_approved_videos_7d": f"Minimum {SAFETY_RULES['min_approved_videos_7d']} approved videos in last 7 days",
            "max_error_rate_pct": f"Maximum {SAFETY_RULES['max_error_rate_pct']:.0%} error rate",
        },
        "note": "If these rules are violated, system automatically falls back to shadow mode.",
    }


# =============================================================================
# Helper Functions
# =============================================================================


def _status_to_dict(status: GovernanceStatus) -> Dict[str, Any]:
    """Convert GovernanceStatus to dict."""
    return {
        "category": status.category,
        "autonomous_selector_enabled": status.autonomous_selector_enabled,
        "performance_learning_enabled": status.performance_learning_enabled,
        "failure_feedback_enabled": status.failure_feedback_enabled,
        "auto_upload_enabled": status.auto_upload_enabled,
        "max_candidates_per_day": status.max_candidates_per_day,
        "max_uploads_per_day": status.max_uploads_per_day,
        "max_whisper_retries": status.max_whisper_retries,
        "max_gpt_retries": status.max_gpt_retries,
        "daily_cost_cap_usd": status.daily_cost_cap_usd,
        "diversity_cap_pct": status.diversity_cap_pct,
        "min_exposure_pct": status.min_exposure_pct,
        "penalty_impact_cap_pct": status.penalty_impact_cap_pct,
        "exploration_rate": status.exploration_rate,
        "safety_check_passed": status.safety_check_passed,
        "safety_violations": status.safety_violations,
        "auto_fallback_active": status.auto_fallback_active,
        "candidates_generated_today": status.candidates_generated_today,
        "uploads_today": status.uploads_today,
        "cost_today_usd": status.cost_today_usd,
        "last_updated": status.last_updated.isoformat() if status.last_updated else None,
        "updated_by": status.updated_by,
    }


def _safety_to_dict(result: SafetyCheckResult) -> Dict[str, Any]:
    """Convert SafetyCheckResult to dict."""
    return {
        "passed": result.passed,
        "violations": result.violations,
        "metrics": result.metrics,
        "recommendation": result.recommendation,
        "should_fallback": result.should_fallback,
    }


def _frozen_to_dict(pattern: FrozenPatternInfo) -> Dict[str, Any]:
    """Convert FrozenPatternInfo to dict."""
    return {
        "category": pattern.category,
        "entity_type": pattern.entity_type,
        "entity_key": pattern.entity_key,
        "is_frozen": pattern.is_frozen,
        "freeze_reason": pattern.freeze_reason,
        "frozen_by": pattern.frozen_by,
        "frozen_at": pattern.frozen_at.isoformat() if pattern.frozen_at else None,
    }
