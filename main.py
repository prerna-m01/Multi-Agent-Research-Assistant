from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import time
import uvicorn
import traceback

from core.logger import logger

# Database
from database.db import engine
from database.models import Base

# Routers
from api.health import router as health_router
from api.research import router as research_router
from api.history import router as history_router
from api.export import router as export_router
from api.upload import router as upload_router
from api.chat import router as chat_router
from api.stats import router as stats_router
from api.documents import router as documents_router
from api.jobs import router as jobs_router
from api.report import router as report_router


# -----------------------------
# Create database tables
# -----------------------------
Base.metadata.create_all(bind=engine)


# -----------------------------
# FastAPI App
# -----------------------------
app = FastAPI(
    title="Multi-Agent Research Assistant",
    version="1.3.0"
)


# -----------------------------
# Middleware
# -----------------------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()

    response = await call_next(request)

    duration = time.time() - start

    logger.info(
        f"{request.method} "
        f"{request.url.path} "
        f"{duration:.2f}s"
    )

    return response


# -----------------------------
# Global Exception Handler
# -----------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):

    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": str(exc)
        }
    )


# -----------------------------
# Health Check
# -----------------------------
@app.get("/")
def root():
    return {
        "success": True,
        "message": "Multi-Agent Research Assistant Running"
    }


# -----------------------------
# Register Routers
# -----------------------------
app.include_router(health_router)
app.include_router(research_router)
app.include_router(history_router)
app.include_router(export_router)
app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(stats_router)
app.include_router(documents_router)
app.include_router(jobs_router)
app.include_router(report_router)


# -----------------------------
# Startup Event
# -----------------------------
@app.on_event("startup")
async def startup_event():
    logger.info("Application started successfully")


# -----------------------------
# Run Server
# -----------------------------
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=False
    )