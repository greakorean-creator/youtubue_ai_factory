"""
Phase 8: API Layer for Human Ops & Governance

Provides REST API endpoints for:
- 8.1: Dashboard metrics and monitoring
- 8.2: Content review and approval workflows
- 8.3: Governance configuration and controls

Can be run standalone or integrated with existing infrastructure.
"""

from api.app import create_app
from api.routes import dashboard, review, governance

__all__ = [
    "create_app",
    "dashboard",
    "review",
    "governance",
]
