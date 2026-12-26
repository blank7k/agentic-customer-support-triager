from fastapi import APIRouter, Response
from api.schemas.common import HealthStatus
from api.database.client import get_supabase_admin_client
import time

router = APIRouter(prefix="/health", tags=["Health"])

@router.get("/liveness", response_model=HealthStatus)
def get_liveness():
    """Simple probe verifying that the FastAPI server process is active."""
    return HealthStatus(status="healthy")

@router.get("/readiness", response_model=HealthStatus)
def get_readiness(response: Response):
    """Check the backend's own database access without reading any customer rows."""
    start = time.perf_counter()
    try:
        # Anonymous table access is deliberately disabled. Keep this query fixed.
        get_supabase_admin_client().table("conversations").select("id").limit(0).execute()
    except Exception:
        response.status_code = 503
        status, db = "unready", "unavailable"
    else:
        status, db = "ready", "connected"
    return HealthStatus(status=status, details={
        "supabase_db": db,
        "latency_seconds": time.perf_counter() - start,
    })
