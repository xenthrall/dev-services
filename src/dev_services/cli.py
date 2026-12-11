"""Configuración inicial y comandos de uso diario de dev-services."""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from tempfile import NamedTemporaryFile

from .core.docker_control import UP_ARGS, compose, get_config, run_docker
from .core.errors import DockerError
from .core.paths import ENV_EXAMPLE, ENV_FILE
from .web import run_panel


def prepare_environment() -> None:
    if ENV_FILE.exists():
        return

    config = get_config()
    existing = set(run_docker("volume", "ls", "--format", "{{.Name}}", timeout=20).splitlines())
    volumes = config.get("volumes", {})
    has_postgres = volumes.get("postgres_data", {}).get("name") in existing
    has_mysql = volumes.get("mysql_data", {}).get("name") in existing

    replacements = {}
    if not has_postgres:
        replacements["POSTGRES_PASSWORD"] = secrets.token_urlsafe(24)
    if has_mysql:
        # Es el esquema que inicializaba la versión anterior sin .env.
        replacements["MYSQL_DATABASE"] = "mysql"
    else:
        replacements["MYSQL_PASSWORD"] = secrets.token_urlsafe(24)
        replacements["MYSQL_ROOT_PASSWORD"] = secrets.token_urlsafe(24)

    lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
    temporary = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=ENV_FILE.parent, delete=False
    )
    try:
        with temporary:
            for line in lines:
                key = line.partition("=")[0]
                print(f"{key}={replacements[key]}" if key in replacements else line, file=temporary)
        # Publica el archivo ya escrito sin sobrescribir otro .env concurrente.
        os.link(temporary.name, ENV_FILE)
    except FileExistsError:
        return
    finally:
        os.unlink(temporary.name)

    print(f"Configuración creada en {ENV_FILE}.", flush=True)
    if has_postgres or has_mysql:
        print("Se conservaron los valores de inicio anteriores para los volúmenes SQL existentes.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Servicios Docker para desarrollo local.")
    commands = parser.add_subparsers(dest="command", required=True)

    descriptions = {
        "setup": "Crea .env si falta y arranca los servicios.",
        "up": "Arranca y espera a que los servicios estén disponibles.",
        "stop": "Detiene los servicios y conserva sus datos.",
        "status": "Muestra puertos y estado de los contenedores.",
        "logs": "Muestra los logs recientes.",
        "panel": "Abre el servidor del panel web local.",
    }
    for name, help_text in descriptions.items():
        command = commands.add_parser(name, help=help_text, description=help_text)
        if name != "panel":
            command.add_argument("services", nargs="*", metavar="SERVICIO", help="Omitir para todos.")
        if name == "setup":
            command.add_argument("--no-start", action="store_true", help="Solo prepara .env.")
        if name == "logs":
            command.add_argument("-f", "--follow", action="store_true", help="Sigue los logs.")
        if name == "panel":
            command.add_argument("--port", type=int, metavar="PUERTO", help="Puerto del panel local.")

    args = parser.parse_args(argv)
    try:
        if args.command == "panel":
            if args.port is not None and not 1 <= args.port <= 65535:
                parser.error("--port debe estar entre 1 y 65535.")
            run_panel(args.port)
            return 0

        services = ["--", *args.services] if args.services else []
        if args.command in {"setup", "up"}:
            prepare_environment()
            if getattr(args, "no_start", False):
                return 0
            compose(*UP_ARGS, *services, capture=False)
            compose("ps", "--all", *services, capture=False)
        elif args.command == "status":
            compose("ps", "--all", *services, capture=False)
        elif args.command == "logs":
            follow = ["--follow"] if args.follow else []
            compose("logs", "--tail", "100", *follow, *services, capture=False)
        else:
            compose("stop", *services, capture=False)
    except (DockerError, OSError) as exc:
        print(f"dev-services: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
