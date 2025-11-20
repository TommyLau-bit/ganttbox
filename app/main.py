from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from .routes.health import router as health_router
from .routes.alerts import router as alerts_router
from .routes.market import router as market_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="GanttGold API",
        version="0.1.0",
        description="""
        GanttGold - Precision Swing Trading App for XAU/USD
        
        ## Features
        - Real-time equilibrium box detection using weekly swing highs/lows
        - Supply/Demand zone detection with mitigation tracking
        - Automated trading signal generation with confluence validation
        - Performance tracking and analytics
        - Multi-channel alert notifications (Telegram, Discord, Email, SMS, Pushover)
        - Alert management (snoozing, deduplication)
        - Market hours awareness
        
        ## Market Data Endpoints
        - `GET /market/equilibrium` - Get current equilibrium box data
        - `GET /market/equilibrium/preview` - Visual dashboard
        - `GET /market/equilibrium/export` - Export box data as JSON
        - `GET /market/status` - Get market open/closed status
        
        ## Alert Endpoints
        - `GET /alerts/` - List and filter alerts
        - `GET /alerts/stats` - Performance statistics
        - `GET /alerts/dashboard` - Alert history dashboard (HTML)
        - `POST /alerts/{id}/snooze` - Snooze an alert for N hours
        - `POST /alerts/{id}/unsnooze` - Remove snooze from an alert
        
        ## Health
        - `GET /health` - Health check endpoint
        
        ## API Documentation
        - `GET /docs` - Interactive API documentation (Swagger UI)
        - `GET /redoc` - Alternative API documentation (ReDoc)
        """,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.include_router(health_router, tags=["health"])
    app.include_router(alerts_router, prefix="/alerts", tags=["alerts"])
    app.include_router(market_router, prefix="/market", tags=["market"])
    return app


app = create_app()


