"""
Phase 8.1: System Operations Dashboard

Provides unified monitoring view of:
- Generation performance (KPI overview)
- Learning system health (structure/hook/title scores)
- Diversity and stability metrics
- Failure feedback monitoring
- Autonomous selector diagnostics
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select, and_, case, desc

from src.database.connection import get_db_session
from src.database.models import (
    CandidateContent,
    UploadedVideo,
    VideoPerformanceSnapshot,
    StructureScore,
    HookScore,
    TitlePatternScore,
    PenaltyScore,
    FailureEvent,
    FailureAttribution,
    SelectionDecision,
    ReviewLog,
    DailyMetrics,
    UploadQueue,
)


# =============================================================================
# Data Transfer Objects
# =============================================================================


@dataclass
class KPIOverview:
    """KPI metrics for dashboard display."""

    category: str
    period_days: int

    # Generation metrics
    daily_generated: int = 0
    total_generated: int = 0

    # Review metrics
    approved_count: int = 0
    rejected_count: int = 0
    approval_ratio: float = 0.0

    # Upload metrics
    uploads_today: int = 0
    uploads_period: int = 0

    # Performance metrics
    avg_nps_24h: Optional[float] = None
    avg_retention_3s: Optional[float] = None
    avg_engagement_rate: Optional[float] = None

    # Cost metrics (estimated)
    whisper_cost_usd: float = 0.0
    gpt_cost_usd: float = 0.0
    total_cost_usd: float = 0.0


@dataclass
class EntityHealthMetric:
    """Health metric for a structure/hook/title entity."""

    entity_type: str
    entity_key: str
    category: str

    # Performance score (Phase 6)
    performance_score: float = 50.0
    performance_confidence: float = 0.0
    performance_samples: int = 0

    # Penalty score (Phase 4.5)
    penalty_score: float = 0.0
    penalty_samples: int = 0
    failure_types: Dict[str, int] = field(default_factory=dict)

    # Combined health indicator
    health_status: str = "healthy"  # "healthy", "warning", "critical"
    health_reason: Optional[str] = None


@dataclass
class DiversityMetrics:
    """Diversity and balance metrics."""

    category: str
    period_days: int

    # Structure distribution
    structure_distribution: Dict[str, float] = field(default_factory=dict)
    structure_dominant: Optional[str] = None
    structure_dominance_pct: float = 0.0

    # Hook distribution
    hook_distribution: Dict[str, float] = field(default_factory=dict)
    hook_dominant: Optional[str] = None
    hook_dominance_pct: float = 0.0

    # Alerts
    dominance_alerts: List[Dict[str, Any]] = field(default_factory=list)
    exposure_violations: List[Dict[str, Any]] = field(default_factory=list)

    # Overall health
    diversity_health: str = "healthy"  # "healthy", "warning", "critical"


@dataclass
class FailureMonitoring:
    """Failure feedback monitoring data."""

    category: str
    period_hours: int

    # Failure counts
    total_failures: int = 0
    failures_24h: int = 0
    failures_7d: int = 0

    # Top failure types
    top_failure_types: List[Dict[str, Any]] = field(default_factory=list)

    # Attribution breakdown
    structure_attribution_avg: float = 0.0
    hook_attribution_avg: float = 0.0
    title_attribution_avg: float = 0.0

    # Penalty growth
    penalty_growth_trend: List[Dict[str, Any]] = field(default_factory=list)

    # Highest penalty entities
    highest_penalty_entities: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class SelectorDiagnostics:
    """Autonomous selector diagnostics."""

    category: str

    # Operation status
    is_enabled: bool = False
    is_shadow_mode: bool = True

    # Recent decisions
    recent_decisions: List[Dict[str, Any]] = field(default_factory=list)

    # Weight breakdown (latest)
    weight_breakdown: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Guardrail activity
    guardrails_triggered_24h: Dict[str, int] = field(default_factory=dict)

    # Selection distribution
    selection_distribution: Dict[str, int] = field(default_factory=dict)


# =============================================================================
# Dashboard Service
# =============================================================================


class DashboardService:
    """
    Phase 8.1 Dashboard Service.

    Aggregates data from all phases for unified monitoring.
    """

    def __init__(self, category: str):
        """
        Initialize dashboard service.

        Args:
            category: Content category to monitor
        """
        self.category = category

    def get_full_dashboard(
        self,
        period_days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get complete dashboard data.

        Args:
            period_days: Number of days for metrics

        Returns:
            Dictionary with all dashboard panels
        """
        return {
            "kpi_overview": self.get_kpi_overview(period_days),
            "health_metrics": self.get_health_metrics(),
            "diversity_metrics": self.get_diversity_metrics(period_days),
            "failure_monitoring": self.get_failure_monitoring(period_days * 24),
            "selector_diagnostics": self.get_selector_diagnostics(),
            "generated_at": datetime.utcnow().isoformat(),
        }

    def get_kpi_overview(self, period_days: int = 7) -> KPIOverview:
        """Get KPI overview metrics."""
        return get_kpi_overview(self.category, period_days)

    def get_health_metrics(self) -> Dict[str, List[EntityHealthMetric]]:
        """Get health metrics for all entity types."""
        return get_health_metrics(self.category)

    def get_diversity_metrics(self, period_days: int = 7) -> DiversityMetrics:
        """Get diversity and balance metrics."""
        return get_diversity_metrics(self.category, period_days)

    def get_failure_monitoring(self, period_hours: int = 168) -> FailureMonitoring:
        """Get failure monitoring data."""
        return get_failure_monitoring(self.category, period_hours)

    def get_selector_diagnostics(self) -> SelectorDiagnostics:
        """Get autonomous selector diagnostics."""
        return get_selector_diagnostics(self.category)


# =============================================================================
# KPI Overview Functions
# =============================================================================


def get_kpi_overview(category: str, period_days: int = 7) -> KPIOverview:
    """
    Get KPI overview metrics for a category.

    Args:
        category: Content category
        period_days: Number of days to analyze

    Returns:
        KPIOverview with all metrics
    """
    kpi = KPIOverview(category=category, period_days=period_days)
    cutoff = datetime.utcnow() - timedelta(days=period_days)
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    with get_db_session() as session:
        # Generation counts
        generation_stats = session.execute(
            select(
                func.count(CandidateContent.id).label("total"),
                func.sum(case((CandidateContent.created_at >= today_start, 1), else_=0)).label("today"),
            )
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= cutoff,
            )
        ).one()

        kpi.total_generated = generation_stats.total or 0
        kpi.daily_generated = generation_stats.today or 0

        # Review stats
        review_stats = session.execute(
            select(
                func.sum(case((ReviewLog.action == "approved", 1), else_=0)).label("approved"),
                func.sum(case((ReviewLog.action == "rejected", 1), else_=0)).label("rejected"),
            )
            .join(CandidateContent, ReviewLog.candidate_content_id == CandidateContent.id)
            .where(
                CandidateContent.category == category,
                ReviewLog.reviewed_at >= cutoff,
            )
        ).one()

        kpi.approved_count = review_stats.approved or 0
        kpi.rejected_count = review_stats.rejected or 0

        total_reviewed = kpi.approved_count + kpi.rejected_count
        if total_reviewed > 0:
            kpi.approval_ratio = kpi.approved_count / total_reviewed

        # Upload stats
        upload_stats = session.execute(
            select(
                func.count(UploadQueue.id).label("total"),
                func.sum(case((UploadQueue.uploaded_at >= today_start, 1), else_=0)).label("today"),
            )
            .where(
                UploadQueue.category == category,
                UploadQueue.status == "uploaded",
                UploadQueue.uploaded_at >= cutoff,
            )
        ).one()

        kpi.uploads_period = upload_stats.total or 0
        kpi.uploads_today = upload_stats.today or 0

        # Performance metrics (24h snapshots)
        perf_stats = session.execute(
            select(
                func.avg(VideoPerformanceSnapshot.retention_3s).label("avg_retention"),
                func.avg(VideoPerformanceSnapshot.engagement_rate).label("avg_engagement"),
            )
            .join(UploadedVideo, VideoPerformanceSnapshot.video_id == UploadedVideo.youtube_video_id)
            .where(
                UploadedVideo.category == category,
                VideoPerformanceSnapshot.hours_since_upload == 24,
                VideoPerformanceSnapshot.created_at >= cutoff,
            )
        ).one()

        kpi.avg_retention_3s = perf_stats.avg_retention
        kpi.avg_engagement_rate = perf_stats.avg_engagement

        # Calculate NPS if we have data
        if kpi.avg_retention_3s and kpi.avg_engagement_rate:
            kpi.avg_nps_24h = (kpi.avg_retention_3s * 0.5 + kpi.avg_engagement_rate * 0.5) * 100

    return kpi


# =============================================================================
# Health Metrics Functions
# =============================================================================


def get_health_metrics(category: str) -> Dict[str, List[EntityHealthMetric]]:
    """
    Get health metrics for structures, hooks, and titles.

    Args:
        category: Content category

    Returns:
        Dictionary with entity type -> list of health metrics
    """
    result = {
        "structures": [],
        "hooks": [],
        "titles": [],
    }

    with get_db_session() as session:
        # Structure health
        structures = session.execute(
            select(StructureScore)
            .where(StructureScore.category == category)
            .order_by(desc(StructureScore.score))
        ).scalars().all()

        for s in structures:
            penalty = _get_penalty_for_entity(session, category, "structure", s.structure_template)
            health = _calculate_health_status(s.score, s.confidence, penalty)

            result["structures"].append(EntityHealthMetric(
                entity_type="structure",
                entity_key=s.structure_template,
                category=category,
                performance_score=s.score,
                performance_confidence=s.confidence,
                performance_samples=s.sample_count,
                penalty_score=penalty.penalty_score if penalty else 0.0,
                penalty_samples=penalty.sample_count if penalty else 0,
                failure_types=penalty.failure_type_counts if penalty and penalty.failure_type_counts else {},
                health_status=health[0],
                health_reason=health[1],
            ))

        # Hook health
        hooks = session.execute(
            select(HookScore)
            .where(HookScore.category == category)
            .order_by(desc(HookScore.score))
        ).scalars().all()

        for h in hooks:
            penalty = _get_penalty_for_entity(session, category, "hook", h.hook_type)
            health = _calculate_health_status(h.score, h.confidence, penalty)

            result["hooks"].append(EntityHealthMetric(
                entity_type="hook",
                entity_key=h.hook_type,
                category=category,
                performance_score=h.score,
                performance_confidence=h.confidence,
                performance_samples=h.sample_count,
                penalty_score=penalty.penalty_score if penalty else 0.0,
                penalty_samples=penalty.sample_count if penalty else 0,
                failure_types=penalty.failure_type_counts if penalty and penalty.failure_type_counts else {},
                health_status=health[0],
                health_reason=health[1],
            ))

        # Title pattern health
        titles = session.execute(
            select(TitlePatternScore)
            .where(TitlePatternScore.category == category)
            .order_by(desc(TitlePatternScore.score))
            .limit(20)  # Top 20 patterns
        ).scalars().all()

        for t in titles:
            penalty = _get_penalty_for_entity(session, category, "title", t.pattern_signature)
            health = _calculate_health_status(t.score, t.confidence, penalty)

            result["titles"].append(EntityHealthMetric(
                entity_type="title",
                entity_key=t.pattern_signature,
                category=category,
                performance_score=t.score,
                performance_confidence=t.confidence,
                performance_samples=t.sample_count,
                penalty_score=penalty.penalty_score if penalty else 0.0,
                penalty_samples=penalty.sample_count if penalty else 0,
                failure_types=penalty.failure_type_counts if penalty and penalty.failure_type_counts else {},
                health_status=health[0],
                health_reason=health[1],
            ))

    return result


def _get_penalty_for_entity(session, category: str, entity_type: str, entity_key: str):
    """Get penalty score for an entity."""
    return session.execute(
        select(PenaltyScore)
        .where(
            PenaltyScore.category == category,
            PenaltyScore.entity_type == entity_type,
            PenaltyScore.entity_key == entity_key,
        )
    ).scalar_one_or_none()


def _calculate_health_status(
    perf_score: float,
    confidence: float,
    penalty,
) -> Tuple[str, Optional[str]]:
    """Calculate health status based on metrics."""
    penalty_score = penalty.penalty_score if penalty else 0.0

    # Critical: high penalty OR very low performance
    if penalty_score > 0.5:
        return "critical", f"High penalty score ({penalty_score:.2f})"
    if perf_score < 30 and confidence > 0.5:
        return "critical", f"Low performance score ({perf_score:.0f})"

    # Warning: moderate penalty OR low performance
    if penalty_score > 0.2:
        return "warning", f"Elevated penalty ({penalty_score:.2f})"
    if perf_score < 45 and confidence > 0.3:
        return "warning", f"Below average performance ({perf_score:.0f})"

    return "healthy", None


# =============================================================================
# Diversity Metrics Functions
# =============================================================================


def get_diversity_metrics(category: str, period_days: int = 7) -> DiversityMetrics:
    """
    Get diversity and balance metrics.

    Args:
        category: Content category
        period_days: Number of days to analyze

    Returns:
        DiversityMetrics with distribution data
    """
    metrics = DiversityMetrics(category=category, period_days=period_days)
    cutoff = datetime.utcnow() - timedelta(days=period_days)

    with get_db_session() as session:
        # Structure distribution
        structure_dist = session.execute(
            select(
                CandidateContent.structure_template,
                func.count(CandidateContent.id).label("count"),
            )
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= cutoff,
                CandidateContent.structure_template.isnot(None),
            )
            .group_by(CandidateContent.structure_template)
        ).all()

        total_structures = sum(r.count for r in structure_dist)
        if total_structures > 0:
            metrics.structure_distribution = {
                r.structure_template: r.count / total_structures
                for r in structure_dist
            }

            # Find dominant structure
            if metrics.structure_distribution:
                dominant = max(metrics.structure_distribution.items(), key=lambda x: x[1])
                metrics.structure_dominant = dominant[0]
                metrics.structure_dominance_pct = dominant[1]

                # Check for dominance alert
                if dominant[1] > 0.40:
                    metrics.dominance_alerts.append({
                        "entity_type": "structure",
                        "entity_key": dominant[0],
                        "dominance_pct": dominant[1],
                        "threshold": 0.40,
                    })

        # Hook distribution
        hook_dist = session.execute(
            select(
                CandidateContent.hook_type,
                func.count(CandidateContent.id).label("count"),
            )
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= cutoff,
                CandidateContent.hook_type.isnot(None),
            )
            .group_by(CandidateContent.hook_type)
        ).all()

        total_hooks = sum(r.count for r in hook_dist)
        if total_hooks > 0:
            metrics.hook_distribution = {
                r.hook_type: r.count / total_hooks
                for r in hook_dist
            }

            # Find dominant hook
            if metrics.hook_distribution:
                dominant = max(metrics.hook_distribution.items(), key=lambda x: x[1])
                metrics.hook_dominant = dominant[0]
                metrics.hook_dominance_pct = dominant[1]

                # Check for dominance alert
                if dominant[1] > 0.40:
                    metrics.dominance_alerts.append({
                        "entity_type": "hook",
                        "entity_key": dominant[0],
                        "dominance_pct": dominant[1],
                        "threshold": 0.40,
                    })

        # Check exposure violations
        min_exposure = 0.05
        for entity_type, distribution in [
            ("structure", metrics.structure_distribution),
            ("hook", metrics.hook_distribution),
        ]:
            for key, pct in distribution.items():
                if pct < min_exposure:
                    metrics.exposure_violations.append({
                        "entity_type": entity_type,
                        "entity_key": key,
                        "exposure_pct": pct,
                        "min_required": min_exposure,
                    })

        # Determine overall health
        if metrics.dominance_alerts:
            metrics.diversity_health = "warning"
        if len(metrics.dominance_alerts) > 1 or any(
            a["dominance_pct"] > 0.50 for a in metrics.dominance_alerts
        ):
            metrics.diversity_health = "critical"

    return metrics


# =============================================================================
# Failure Monitoring Functions
# =============================================================================


def get_failure_monitoring(category: str, period_hours: int = 168) -> FailureMonitoring:
    """
    Get failure feedback monitoring data.

    Args:
        category: Content category
        period_hours: Hours to look back (default 7 days)

    Returns:
        FailureMonitoring with failure data
    """
    monitoring = FailureMonitoring(category=category, period_hours=period_hours)
    cutoff = datetime.utcnow() - timedelta(hours=period_hours)
    cutoff_24h = datetime.utcnow() - timedelta(hours=24)
    cutoff_7d = datetime.utcnow() - timedelta(days=7)

    with get_db_session() as session:
        # Total failures in period
        monitoring.total_failures = session.execute(
            select(func.count(FailureEvent.id))
            .where(
                FailureEvent.category == category,
                FailureEvent.created_at >= cutoff,
            )
        ).scalar() or 0

        # 24h failures
        monitoring.failures_24h = session.execute(
            select(func.count(FailureEvent.id))
            .where(
                FailureEvent.category == category,
                FailureEvent.created_at >= cutoff_24h,
            )
        ).scalar() or 0

        # 7d failures
        monitoring.failures_7d = session.execute(
            select(func.count(FailureEvent.id))
            .where(
                FailureEvent.category == category,
                FailureEvent.created_at >= cutoff_7d,
            )
        ).scalar() or 0

        # Top failure types
        top_types = session.execute(
            select(
                FailureEvent.failure_type,
                func.count(FailureEvent.id).label("count"),
                func.avg(FailureEvent.severity).label("avg_severity"),
            )
            .where(
                FailureEvent.category == category,
                FailureEvent.created_at >= cutoff_7d,
            )
            .group_by(FailureEvent.failure_type)
            .order_by(desc("count"))
            .limit(5)
        ).all()

        monitoring.top_failure_types = [
            {
                "failure_type": r.failure_type,
                "count": r.count,
                "avg_severity": round(r.avg_severity, 2) if r.avg_severity else 0,
            }
            for r in top_types
        ]

        # Attribution breakdown
        attr_stats = session.execute(
            select(
                func.avg(FailureAttribution.structure_blame).label("structure"),
                func.avg(FailureAttribution.hook_blame).label("hook"),
                func.avg(FailureAttribution.title_blame).label("title"),
            )
            .where(
                FailureAttribution.category == category,
                FailureAttribution.created_at >= cutoff_7d,
            )
        ).one()

        monitoring.structure_attribution_avg = round(attr_stats.structure or 0, 3)
        monitoring.hook_attribution_avg = round(attr_stats.hook or 0, 3)
        monitoring.title_attribution_avg = round(attr_stats.title or 0, 3)

        # Highest penalty entities
        top_penalties = session.execute(
            select(PenaltyScore)
            .where(
                PenaltyScore.category == category,
                PenaltyScore.penalty_score > 0,
            )
            .order_by(desc(PenaltyScore.penalty_score))
            .limit(10)
        ).scalars().all()

        monitoring.highest_penalty_entities = [
            {
                "entity_type": p.entity_type,
                "entity_key": p.entity_key,
                "penalty_score": round(p.penalty_score, 3),
                "sample_count": p.sample_count,
                "last_failure": p.last_failure_at.isoformat() if p.last_failure_at else None,
            }
            for p in top_penalties
        ]

    return monitoring


# =============================================================================
# Selector Diagnostics Functions
# =============================================================================


def get_selector_diagnostics(category: str) -> SelectorDiagnostics:
    """
    Get autonomous selector diagnostics.

    Args:
        category: Content category

    Returns:
        SelectorDiagnostics with selector data
    """
    from src.database.models import AutonomousSelectorConfig

    diagnostics = SelectorDiagnostics(category=category)
    cutoff_24h = datetime.utcnow() - timedelta(hours=24)

    with get_db_session() as session:
        # Get config
        config = session.execute(
            select(AutonomousSelectorConfig)
            .where(AutonomousSelectorConfig.category == category)
        ).scalar_one_or_none()

        if config:
            diagnostics.is_enabled = config.enable_autonomous_selector
            diagnostics.is_shadow_mode = config.shadow_mode

        # Recent decisions
        recent = session.execute(
            select(SelectionDecision)
            .where(
                SelectionDecision.category == category,
                SelectionDecision.was_selected == True,
                SelectionDecision.created_at >= cutoff_24h,
            )
            .order_by(desc(SelectionDecision.created_at))
            .limit(20)
        ).scalars().all()

        diagnostics.recent_decisions = [
            {
                "entity_type": d.entity_type,
                "entity_key": d.entity_key,
                "viral_score": round(d.viral_score, 3) if d.viral_score else None,
                "performance_score": round(d.performance_score, 3) if d.performance_score else None,
                "penalty_score": round(d.penalty_score, 3) if d.penalty_score else None,
                "final_weight": round(d.final_weight, 4) if d.final_weight else None,
                "execution_mode": d.execution_mode,
                "guardrail_applied": d.guardrail_applied,
                "created_at": d.created_at.isoformat(),
            }
            for d in recent
        ]

        # Selection distribution
        distribution = session.execute(
            select(
                SelectionDecision.entity_type,
                SelectionDecision.entity_key,
                func.count(SelectionDecision.id).label("count"),
            )
            .where(
                SelectionDecision.category == category,
                SelectionDecision.was_selected == True,
                SelectionDecision.created_at >= cutoff_24h,
            )
            .group_by(SelectionDecision.entity_type, SelectionDecision.entity_key)
        ).all()

        for entity_type, entity_key, count in distribution:
            key = f"{entity_type}:{entity_key}"
            diagnostics.selection_distribution[key] = count

        # Guardrail activity
        guardrails = session.execute(
            select(
                SelectionDecision.guardrail_applied,
                func.count(SelectionDecision.id).label("count"),
            )
            .where(
                SelectionDecision.category == category,
                SelectionDecision.guardrail_applied.isnot(None),
                SelectionDecision.created_at >= cutoff_24h,
            )
            .group_by(SelectionDecision.guardrail_applied)
        ).all()

        diagnostics.guardrails_triggered_24h = {
            g.guardrail_applied: g.count
            for g in guardrails
            if g.guardrail_applied
        }

    return diagnostics
