"""
ArrowEra Trade - Backend API Main Entry Point

Production-grade FastAPI application with comprehensive middleware,
routing, and lifecycle management.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import structlog
import time

from backend.api.routers import (
    auth,
    users,
    market_data,
    signals,
    portfolio,
    strategies,
    backtest,
    agents,
    workflows,
    health,
)
from backend.db.session import init_db, close_db
from backend.middleware.logging import LoggingMiddleware
from backend.middleware.rate_limit import RateLimitMiddleware
from backend.middleware.security import SecurityMiddleware
from backend.config import settings

# Configure structured logging
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events."""
    # Startup
    logger.info("Starting ArrowEra Trade API", version=settings.VERSION)
    
    try:
        # Initialize database connections
        await init_db()
        logger.info("Database connections initialized")
        
        # Initialize Redis connection
        # await init_redis()
        # logger.info("Redis connection initialized")
        
        # Initialize Kafka/NATS event bus
        # await init_event_bus()
        # logger.info("Event bus initialized")
        
        # Load AI models
        # await load_ai_models()
        # logger.info("AI models loaded")
        
        logger.info("ArrowEra Trade API started successfully")
        
    except Exception as e:
        logger.error("Failed to start application", error=str(e))
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down ArrowEra Trade API")
    
    # Close database connections
    await close_db()
    logger.info("Database connections closed")
    
    # Close Redis connection
    # await close_redis()
    
    # Close event bus
    # await close_event_bus()
    
    logger.info("ArrowEra Trade API shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="ArrowEra Trade API",
    description="""
## ArrowEra Trade - Enterprise AI Trading Intelligence Platform
    
ArrowEra Trade is a production-grade, AI-native trading operating system that combines:
    
- **Multi-Agent AI Reasoning**: 14+ specialized AI agents for market analysis
- **Quantitative Analysis**: Advanced factor models and alpha generation
- **Autonomous Research**: AI-powered market research and signal generation
- **Portfolio Intelligence**: Optimization and risk management
- **Strategy Backtesting**: Event-driven backtesting framework
- **Real-time Analytics**: Live market data and streaming analytics
    
### Features
    
- **Authentication**: JWT-based auth with OAuth2 support
- **Rate Limiting**: Configurable rate limits per endpoint
- **Monitoring**: OpenTelemetry tracing and Prometheus metrics
- **Security**: CORS, HTTPS enforcement, security headers
    
### API Sections
    
- **Auth**: Authentication and authorization
- **Users**: User management and profiles
- **Market Data**: Real-time and historical market data
- **Signals**: Trading signal generation and management
- **Portfolio**: Portfolio analytics and optimization
- **Strategies**: Strategy creation and management
- **Backtest**: Historical backtesting engine
- **Agents**: AI agent orchestration and monitoring
- **Workflows**: Visual workflow builder and execution
- **Health**: Health checks and system status
    """,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# Add middleware
app.add_middleware(LoggingMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
    max_age=3600,
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS,
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityMiddleware)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled exceptions."""
    logger.error(
        "Unhandled exception",
        path=request.url.path,
        method=request.method,
        error=str(exc),
        exc_info=True,
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "An unexpected error occurred",
        },
    )


# Include routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(market_data.router, prefix="/api/v1/market-data", tags=["Market Data"])
app.include_router(signals.router, prefix="/api/v1/signals", tags=["Signals"])
app.include_router(portfolio.router, prefix="/api/v1/portfolio", tags=["Portfolio"])
app.include_router(strategies.router, prefix="/api/v1/strategies", tags=["Strategies"])
app.include_router(backtest.router, prefix="/api/v1/backtest", tags=["Backtest"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["Agents"])
app.include_router(workflows.router, prefix="/api/v1/workflows", tags=["Workflows"])
app.include_router(health.router, prefix="/api/health", tags=["Health"])


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "ArrowEra Trade API",
        "version": settings.VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health/live",
    }


@app.get("/api/health/live", tags=["Health"])
async def health_check():
    """Kubernetes liveness probe endpoint."""
    return {"status": "healthy"}


@app.get("/api/health/ready", tags=["Health"])
async def readiness_check():
    """Kubernetes readiness probe endpoint."""
    # Check database connectivity
    # Check Redis connectivity
    # Check event bus connectivity
    return {"status": "ready"}


# Metrics endpoint for Prometheus
@app.get("/metrics", tags=["Monitoring"])
async def metrics():
    """Prometheus metrics endpoint."""
    from prometheus_client import generate_latest
    from fastapi.responses import PlainTextResponse
    
    return PlainTextResponse(generate_latest())


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "backend.api.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS,
        log_level="info" if settings.DEBUG else "warning",
        access_log=True,
    )
