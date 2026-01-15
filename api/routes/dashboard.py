"""
Phase 8.1: Dashboard API Routes

Provides endpoints for system monitoring:
- KPI overview
- Entity health metrics
- Diversity metrics
- Failure monitoring
- Selector diagnostics
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel, Field

from core.ops.dashboard import (
    DashboardService,
    KPIOverview,
    EntityHealthMetric,
    DiversityMetrics,
    FailureMonitoring,
    SelectorDiagnostics,
)


router = APIRouter()


# =============================================================================
# Response Models
# =============================================================================


class KPIResponse(BaseModel):
    """KPI overview response."""

    category: str
    period_days: int

    daily_generated: int
    total_generated: int
    approved_count: int
    rejected_count: int
    approval_ratio: float

    uploads_today: int
    uploads_period: int

    avg_nps_24h: Optional[float] = None
    avg_retention_3s: Optional[float] = None
    avg_engagement_rate: Optional[float] = None

    whisper_cost_usd: float
    gpt_cost_usd: float
    total_cost_usd: float

    class Config:
        """Pydantic config."""
        from_attributes = True


class HealthMetricResponse(BaseModel):
    """Entity health metric response."""

    entity_type: str
    entity_key: str
    category: str

    performance_score: float
    performance_confidence: float
    performance_samples: int

    penalty_score: float
    penalty_samples: int
    failure_types: Dict[str, int]

    health_status: str
    health_reason: Optional[str] = None

    class Config:
        """Pydantic config."""
        from_attributes = True


class DiversityResponse(BaseModel):
    """Diversity metrics response."""

    category: str
    period_days: int

    structure_distribution: Dict[str, float]
    structure_dominant: Optional[str] = None
    structure_dominance_pct: float

    hook_distribution: Dict[str, float]
    hook_dominant: Optional[str] = None
    hook_dominance_pct: float

    dominance_alerts: List[Dict[str, Any]]
    exposure_violations: List[Dict[str, Any]]

    diversity_health: str

    class Config:
        """Pydantic config."""
        from_attributes = True


class FailureMonitoringResponse(BaseModel):
    """Failure monitoring response."""

    category: str
    period_hours: int

    total_failures: int
    failures_24h: int
    failures_7d: int

    top_failure_types: List[Dict[str, Any]]

    structure_attribution_avg: float
    hook_attribution_avg: float
    title_attribution_avg: float

    penalty_growth_trend: List[Dict[str, Any]]
    highest_penalty_entities: List[Dict[str, Any]]

    class Config:
        """Pydantic config."""
        from_attributes = True


class SelectorDiagnosticsResponse(BaseModel):
    """Selector diagnostics response."""

    category: str
    is_enabled: bool
    is_shadow_mode: bool

    recent_decisions: List[Dict[str, Any]]
    weight_breakdown: Dict[str, Dict[str, float]]
    guardrails_triggered_24h: Dict[str, int]
    selection_distribution: Dict[str, int]

    class Config:
        """Pydantic config."""
        from_attributes = True


class FullDashboardResponse(BaseModel):
    """Complete dashboard response."""

    kpi_overview: Dict[str, Any]
    health_metrics: Dict[str, List[Dict[str, Any]]]
    diversity_metrics: Dict[str, Any]
    failure_monitoring: Dict[str, Any]
    selector_diagnostics: Dict[str, Any]
    generated_at: str

    class Config:
        """Pydantic config."""
        from_attributes = True


# =============================================================================
# Endpoints
# =============================================================================


@router.get(
    "/{category}",
    response_model=FullDashboardResponse,
    summary="Get full dashboard",
    description="Get complete dashboard data including all panels.",
)
async def get_full_dashboard(
    category: str,
    period_days: int = Query(7, ge=1, le=90, description="Period in days for metrics"),
):
    """Get complete dashboard for a category."""
    try:
        service = DashboardService(category)
        dashboard = service.get_full_dashboard(period_days)

        # Convert dataclasses to dicts for response
        return FullDashboardResponse(
            kpi_overview=_kpi_to_dict(dashboard["kpi_overview"]),
            health_metrics={
                entity_type: [_health_to_dict(h) for h in metrics]
                for entity_type, metrics in dashboard["health_metrics"].items()
            },
            diversity_metrics=_diversity_to_dict(dashboard["diversity_metrics"]),
            failure_monitoring=_failure_to_dict(dashboard["failure_monitoring"]),
            selector_diagnostics=_selector_to_dict(dashboard["selector_diagnostics"]),
            generated_at=dashboard["generated_at"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{category}/kpi",
    response_model=KPIResponse,
    summary="Get KPI overview",
    description="Get KPI metrics including generation, approval, and upload stats.",
)
async def get_kpi_overview(
    category: str,
    period_days: int = Query(7, ge=1, le=90),
):
    """Get KPI overview for a category."""
    service = DashboardService(category)
    kpi = service.get_kpi_overview(period_days)
    return KPIResponse(**_kpi_to_dict(kpi))


@router.get(
    "/{category}/health",
    summary="Get health metrics",
    description="Get health metrics for structures, hooks, and titles.",
)
async def get_health_metrics(category: str):
    """Get entity health metrics."""
    service = DashboardService(category)
    health = service.get_health_metrics()

    return {
        entity_type: [_health_to_dict(h) for h in metrics]
        for entity_type, metrics in health.items()
    }


@router.get(
    "/{category}/diversity",
    response_model=DiversityResponse,
    summary="Get diversity metrics",
    description="Get diversity and balance metrics with alerts.",
)
async def get_diversity_metrics(
    category: str,
    period_days: int = Query(7, ge=1, le=90),
):
    """Get diversity metrics."""
    service = DashboardService(category)
    diversity = service.get_diversity_metrics(period_days)
    return DiversityResponse(**_diversity_to_dict(diversity))


@router.get(
    "/{category}/failures",
    response_model=FailureMonitoringResponse,
    summary="Get failure monitoring",
    description="Get failure events and penalty tracking data.",
)
async def get_failure_monitoring(
    category: str,
    period_hours: int = Query(168, ge=1, le=720, description="Hours to look back"),
):
    """Get failure monitoring data."""
    service = DashboardService(category)
    failures = service.get_failure_monitoring(period_hours)
    return FailureMonitoringResponse(**_failure_to_dict(failures))


@router.get(
    "/{category}/selector",
    response_model=SelectorDiagnosticsResponse,
    summary="Get selector diagnostics",
    description="Get autonomous selector diagnostics and recent decisions.",
)
async def get_selector_diagnostics(category: str):
    """Get selector diagnostics."""
    service = DashboardService(category)
    diagnostics = service.get_selector_diagnostics()
    return SelectorDiagnosticsResponse(**_selector_to_dict(diagnostics))


# =============================================================================
# Helper Functions
# =============================================================================


def _kpi_to_dict(kpi: KPIOverview) -> Dict[str, Any]:
    """Convert KPIOverview to dict."""
    return {
        "category": kpi.category,
        "period_days": kpi.period_days,
        "daily_generated": kpi.daily_generated,
        "total_generated": kpi.total_generated,
        "approved_count": kpi.approved_count,
        "rejected_count": kpi.rejected_count,
        "approval_ratio": kpi.approval_ratio,
        "uploads_today": kpi.uploads_today,
        "uploads_period": kpi.uploads_period,
        "avg_nps_24h": kpi.avg_nps_24h,
        "avg_retention_3s": kpi.avg_retention_3s,
        "avg_engagement_rate": kpi.avg_engagement_rate,
        "whisper_cost_usd": kpi.whisper_cost_usd,
        "gpt_cost_usd": kpi.gpt_cost_usd,
        "total_cost_usd": kpi.total_cost_usd,
    }


def _health_to_dict(health: EntityHealthMetric) -> Dict[str, Any]:
    """Convert EntityHealthMetric to dict."""
    return {
        "entity_type": health.entity_type,
        "entity_key": health.entity_key,
        "category": health.category,
        "performance_score": health.performance_score,
        "performance_confidence": health.performance_confidence,
        "performance_samples": health.performance_samples,
        "penalty_score": health.penalty_score,
        "penalty_samples": health.penalty_samples,
        "failure_types": health.failure_types,
        "health_status": health.health_status,
        "health_reason": health.health_reason,
    }


def _diversity_to_dict(diversity: DiversityMetrics) -> Dict[str, Any]:
    """Convert DiversityMetrics to dict."""
    return {
        "category": diversity.category,
        "period_days": diversity.period_days,
        "structure_distribution": diversity.structure_distribution,
        "structure_dominant": diversity.structure_dominant,
        "structure_dominance_pct": diversity.structure_dominance_pct,
        "hook_distribution": diversity.hook_distribution,
        "hook_dominant": diversity.hook_dominant,
        "hook_dominance_pct": diversity.hook_dominance_pct,
        "dominance_alerts": diversity.dominance_alerts,
        "exposure_violations": diversity.exposure_violations,
        "diversity_health": diversity.diversity_health,
    }


def _failure_to_dict(failure: FailureMonitoring) -> Dict[str, Any]:
    """Convert FailureMonitoring to dict."""
    return {
        "category": failure.category,
        "period_hours": failure.period_hours,
        "total_failures": failure.total_failures,
        "failures_24h": failure.failures_24h,
        "failures_7d": failure.failures_7d,
        "top_failure_types": failure.top_failure_types,
        "structure_attribution_avg": failure.structure_attribution_avg,
        "hook_attribution_avg": failure.hook_attribution_avg,
        "title_attribution_avg": failure.title_attribution_avg,
        "penalty_growth_trend": failure.penalty_growth_trend,
        "highest_penalty_entities": failure.highest_penalty_entities,
    }


def _selector_to_dict(selector: SelectorDiagnostics) -> Dict[str, Any]:
    """Convert SelectorDiagnostics to dict."""
    return {
        "category": selector.category,
        "is_enabled": selector.is_enabled,
        "is_shadow_mode": selector.is_shadow_mode,
        "recent_decisions": selector.recent_decisions,
        "weight_breakdown": selector.weight_breakdown,
        "guardrails_triggered_24h": selector.guardrails_triggered_24h,
        "selection_distribution": selector.selection_distribution,
    }
