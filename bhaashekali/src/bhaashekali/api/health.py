from fastapi import APIRouter, Response

from bhaashekali.application.health_service import CheckStatus, HealthReport, HealthService


def health_router(health: HealthService) -> APIRouter:
    router = APIRouter()

    @router.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/health", response_model=HealthReport)
    @router.get("/health/ready", response_model=HealthReport)
    def ready(response: Response) -> HealthReport:
        report = health.report()
        if report.status is CheckStatus.FAIL:
            response.status_code = 503
        return report

    return router
