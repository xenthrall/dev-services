"""Vista de servicio a partir de la configuración y el estado de Compose."""

from .docker_control import get_config, get_statuses
from .errors import DockerError
from .models import ServiceInfo


def _status_label(state: str, health: str) -> str:
    if state == "running":
        return {
            "healthy": "Disponible",
            "starting": "Iniciando",
            "unhealthy": "Sin respuesta",
        }.get(health, "En ejecución")
    return {
        "restarting": "Reiniciando",
        "paused": "Pausado",
        "dead": "Falló",
    }.get(state, "Detenido")


def get_services() -> tuple[list[ServiceInfo], str | None, str | None]:
    try:
        config = get_config()["services"]
    except (DockerError, KeyError) as exc:
        return [], f"No se pudo leer la configuración de Compose: {exc}", None

    warning = None
    try:
        statuses = get_statuses()
    except DockerError as exc:
        statuses = {}
        warning = f"No se pudo consultar el estado de Docker: {exc}"

    services = []
    for name, definition in sorted(config.items()):
        port = next(
            (port for port in definition.get("ports", []) if port.get("published")), {}
        )
        env = definition.get("environment", {})
        passwords = {key: value for key, value in env.items() if key.endswith("_PASSWORD")}
        password = next(
            (value for key, value in passwords.items() if not key.endswith("_ROOT_PASSWORD")),
            next(iter(passwords.values()), None),
        )
        state, health = statuses.get(name, ("", ""))
        services.append(
            ServiceInfo(
                name=name,
                image=definition.get("image", ""),
                host=port.get("host_ip", "127.0.0.1"),
                port=port.get("published"),
                user=next((value for key, value in env.items() if key.endswith("_USER")), None),
                password=password,
                database=next(
                    (value for key, value in env.items() if key.endswith(("_DB", "_DATABASE"))),
                    None,
                ),
                status="Desconocido" if warning else _status_label(state, health),
            )
        )
    return services, None, warning
