"""Servidor del panel local."""

import os

DEFAULT_PORT = 8787


def run_panel(port: int | None = None) -> None:
    import uvicorn

    if port is None:
        port = int(os.environ.get("MANAGER_PORT", DEFAULT_PORT))
    uvicorn.run("dev_services.web.app:app", host="127.0.0.1", port=port)
