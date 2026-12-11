"""Comandos de Compose compartidos por la terminal y el panel."""

from __future__ import annotations

import json
import subprocess

from .errors import DockerError
from .paths import REPO_ROOT

UP_ARGS = ("up", "-d", "--wait", "--wait-timeout", "120")
COMPOSE_ALL = ("--profile", "*")


def run_docker(*args: str, capture: bool = True, timeout: int | None = None) -> str:
    try:
        result = subprocess.run(
            ["docker", *args],
            cwd=REPO_ROOT,
            capture_output=capture,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise DockerError("Instala Docker y asegúrate de que esté en el PATH.") from exc
    except OSError as exc:
        raise DockerError(f"No se pudo ejecutar Docker: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise DockerError(
            "Docker tardó demasiado. Consulta el estado y los logs antes de reintentar."
        ) from exc

    if result.returncode:
        detail = (result.stderr or "").strip()
        raise DockerError(detail or f"Docker terminó con código {result.returncode}.")
    return result.stdout or ""


def compose(*args: str, capture: bool = True, timeout: int | None = None) -> str:
    return run_docker("compose", *COMPOSE_ALL, *args, capture=capture, timeout=timeout)


def get_config() -> dict:
    output = compose("config", "--format", "json", timeout=20)
    try:
        return json.loads(output)
    except json.JSONDecodeError as exc:
        raise DockerError("Compose no devolvió una configuración JSON válida.") from exc


def get_statuses() -> dict[str, tuple[str, str]]:
    output = compose("ps", "--all", "--format", "json", timeout=20).strip()
    if not output:
        return {}

    # Compose puede emitir un arreglo JSON o un objeto por línea.
    try:
        entries = (
            json.loads(output)
            if output.startswith("[")
            else [json.loads(line) for line in output.splitlines() if line.strip()]
        )
        return {
            entry["Service"]: (entry.get("State", ""), entry.get("Health", ""))
            for entry in entries
        }
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise DockerError("Compose no devolvió un estado JSON válido.") from exc
