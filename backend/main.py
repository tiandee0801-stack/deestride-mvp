from http import HTTPStatus

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import get_settings
from backend.app.routers import (
    admin_coach_replies,
    admin_retrieval_logs,
    admin_risk_tickets,
    admin_stats,
    admin_training_logs,
    admin_users,
    ask,
    assessments,
    camps,
    checkins,
    coach_replies,
    delivery,
    knowledge,
    system,
    training_logs,
    training_video,
    users,
)

from backend.app.services.auth_sessions import require_coach

settings = get_settings()

app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    try:
        code = HTTPStatus(exc.status_code).name.lower()
    except ValueError:
        code = "request_error"
    message = exc.detail if isinstance(exc.detail, str) else "请求无法完成"
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={"detail": exc.detail, "error": {"code": code, "message": message}},
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": fields,
            "error": {"code": "validation_error", "message": "请求字段校验失败"},
        },
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "env": settings.APP_ENV,
    }


app.include_router(system.router, prefix="/api/system")
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(camps.router, prefix="/api/camps")
app.include_router(training_video.router, prefix="/api/training-videos")
app.include_router(delivery.router, prefix="/api/delivery")
app.include_router(checkins.router, prefix="/api/checkins", tags=["checkins"])
app.include_router(assessments.router, prefix="/api/assessments", tags=["assessments"])
app.include_router(training_logs.router, prefix="/api/training-logs", tags=["training-logs"])
app.include_router(coach_replies.router, prefix="/api/coach/replies", tags=["coach-replies"])
app.include_router(admin_users.router, prefix="/api/admin/users", tags=["admin-users"])
app.include_router(
    admin_training_logs.router,
    prefix="/api/admin/training-logs",
    tags=["admin-training-logs"],
)
app.include_router(
    admin_risk_tickets.router,
    prefix="/api/admin/risk-tickets",
    tags=["admin-risk-tickets"],
)
app.include_router(
    admin_coach_replies.router,
    prefix="/api/admin/coach-replies",
    tags=["admin-coach-replies"],
)
app.include_router(admin_stats.router, prefix="/api/admin/stats", tags=["admin-stats"])
app.include_router(
    admin_retrieval_logs.router,
    prefix="/api/admin/retrieval-logs",
    tags=["admin-retrieval-logs"],
)
app.include_router(
    knowledge.router,
    prefix="/api/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(require_coach)],
)
app.include_router(ask.router, prefix="/api/ask", tags=["ask"])
