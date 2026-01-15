"""
FastAPI Application Setup for Phase 8 Human Ops API.

Can be run as:
    uvicorn youtube_ai_factory.api.app:app --reload

Or programmatically:
    from youtube_ai_factory.api.app import create_app
    app = create_app()
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import dashboard, review, governance


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        Configured FastAPI app
    """
    app = FastAPI(
        title="YouTube AI Factory - Human Ops API",
        description=(
            "Phase 8: Human Operations & Governance Layer API.\n\n"
            "Provides endpoints for:\n"
            "- **Dashboard**: System monitoring and KPI metrics\n"
            "- **Review**: Content approval workflows\n"
            "- **Governance**: System controls and policy management"
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS middleware for frontend access
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    app.include_router(
        dashboard.router,
        prefix="/api/v1/dashboard",
        tags=["Dashboard"],
    )
    app.include_router(
        review.router,
        prefix="/api/v1/review",
        tags=["Review"],
    )
    app.include_router(
        governance.router,
        prefix="/api/v1/governance",
        tags=["Governance"],
    )

    @app.get("/health", tags=["Health"])
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "version": "1.0.0"}

    return app


# Create app instance for uvicorn
app = create_app()
