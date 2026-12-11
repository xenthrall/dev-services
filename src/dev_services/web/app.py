"""Panel web local para consultar y gestionar los servicios."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..core.docker_control import UP_ARGS, compose, get_config
from ..core.errors import DockerError
from ..core.paths import ENV_FILE
from ..core.service_manager import get_services

app = FastAPI(title="dev-services", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
web_dir = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=web_dir / "static"), name="static")
templates = Jinja2Templates(directory=web_dir / "templates")
SERVICE_NAMES = {"postgres": "PostgreSQL", "mysql": "MySQL", "redis": "Redis"}


def render(
    request: Request, template: str, message: str = "", failed: bool = False
) -> HTMLResponse:
    services, error, warning = get_services()
    return templates.TemplateResponse(
        request,
        template,
        {
            "services": services,
            "error": error,
            "warning": warning,
            "message": message,
            "failed": failed,
            "has_env": ENV_FILE.exists(),
            "service_names": SERVICE_NAMES,
        },
        headers={"Cache-Control": "no-store"},
        status_code=503 if error and not message else 200,
    )


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return render(request, "index.html")


@app.get("/partials/services", response_class=HTMLResponse)
def services_partial(request: Request) -> HTMLResponse:
    return render(request, "_services.html")


@app.get("/services/{service}/logs", response_class=PlainTextResponse)
def service_logs(service: str) -> PlainTextResponse:
    headers = {"Cache-Control": "no-store"}
    try:
        if service not in get_config().get("services", {}):
            return PlainTextResponse("Servicio desconocido.", status_code=404, headers=headers)
        output = compose(
            "logs", "--tail", "100", "--no-color", "--no-log-prefix", "--", service, timeout=20
        )
    except DockerError as exc:
        return PlainTextResponse(str(exc), status_code=503, headers=headers)
    return PlainTextResponse(output or "Todavía no hay logs para este servicio.", headers=headers)


@app.post("/services/{service}/{action}", response_class=HTMLResponse)
def manage_service(request: Request, service: str, action: str) -> HTMLResponse:
    if request.headers.get("X-Dev-Services") != "1":
        raise HTTPException(status_code=403, detail="Usa los controles del panel local.")
    if action not in {"start", "stop"}:
        raise HTTPException(status_code=404)
    if action == "start" and not ENV_FILE.exists():
        return render(request, "_services.html", "Prepara .env desde la terminal primero.", True)

    name = SERVICE_NAMES.get(service, service)
    try:
        if service not in get_config().get("services", {}):
            raise HTTPException(status_code=404, detail="Servicio desconocido.")
        if action == "start":
            compose(*UP_ARGS, "--", service, timeout=600)
            message = f"{name} está en ejecución."
        else:
            compose("stop", "--", service, timeout=60)
            message = f"{name} se detuvo."
    except DockerError as exc:
        return render(request, "_services.html", str(exc), True)
    return render(request, "_services.html", message)
