"""Datos que el panel muestra por servicio."""

from dataclasses import dataclass


@dataclass
class ServiceInfo:
    name: str
    image: str
    host: str = "127.0.0.1"
    port: str | None = None
    user: str | None = None
    password: str | None = None
    database: str | None = None
    status: str = "Desconocido"
