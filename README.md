# dev-services

PostgreSQL, MySQL y Redis en Docker para reutilizarlos desde tus proyectos locales.

## Arrancar

Necesitas `uv`, Docker en ejecución y Docker Compose con soporte para `up --wait`. `uv` descarga Python 3.12 si hace falta y prepara `.venv` con las versiones de `uv.lock`. El primer arranque puede requerir internet para descargar Python, las dependencias y las imágenes. [Instalación de uv](https://docs.astral.sh/uv/getting-started/installation/)

Desde la raíz del repositorio:

```bash
uv run --locked dev-services setup
uv run --locked dev-services panel
```

`setup` crea `.env` con contraseñas locales y espera a que los servicios estén disponibles. Para iniciar solo PostgreSQL y Redis, usa `setup postgres redis`. Para editar los puertos antes del primer arranque, usa `setup --no-start`.

Abre el panel en [127.0.0.1:8787](http://127.0.0.1:8787). Desde allí puedes iniciar o detener servicios, ver sus logs y copiar sus datos de acceso. Los contenedores siguen activos al cerrar el panel. Si Docker arranca con el equipo, los contenedores que dejaste activos vuelven a arrancar.

## Gestionar desde la terminal

| Quiero… | Comando |
|---|---|
| Ver estado y puertos | `uv run --locked dev-services status` |
| Iniciar un servicio | `uv run --locked dev-services up postgres` |
| Detener un servicio | `uv run --locked dev-services stop postgres` |
| Seguir los logs | `uv run --locked dev-services logs -f postgres` |
| Abrir el panel en otro puerto | `uv run --locked dev-services panel --port 9000` |

Omite el nombre en `up`, `stop`, `status` o `logs` para operar sobre todos. `stop` conserva los datos.

## Conectar un proyecto

| Servicio | Dirección desde tu PC | Datos de acceso en `.env` |
|---|---|---|
| PostgreSQL | `127.0.0.1:5432` | `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` |
| MySQL | `127.0.0.1:3306` | `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` |
| Redis | `127.0.0.1:6379` | Acceso local sin contraseña |

Crea una base y un usuario por proyecto en PostgreSQL o MySQL. Usa un prefijo de claves por proyecto en Redis. Si una app corre en Docker, conéctala a la red de Compose de este repositorio y usa el nombre del servicio como host.

Los tres servicios guardan sus datos en volúmenes nombrados. Las variables de inicialización de PostgreSQL y MySQL se aplican al crear un volumen vacío. Cambia las credenciales de un volumen existente en el propio servidor.

## Mantener el proyecto

`docker-compose.yml` define los servicios. El proyecto Python vive en `src/dev_services/` y usa la configuración de `pyproject.toml`, `.python-version` y `uv.lock` en la raíz.

```bash
uv sync --locked
uv add nombre-del-paquete
uv run --locked uvicorn dev_services.web.app:app --reload --host 127.0.0.1 --port 8787
```

`uv run` sincroniza el entorno al arrancar. `uv sync --locked` sirve para prepararlo por adelantado y `uv add` actualiza las dependencias y el lockfile.

<details>
<summary>Arranque opcional con systemd</summary>

En Linux, guarda esta unidad en `~/.config/systemd/user/dev-services.service`. Usa la ruta de la raíz del repositorio y la de `uv`, que puedes obtener con `command -v uv`.

```ini
[Unit]
Description=Panel local de dev-services

[Service]
WorkingDirectory=/ruta/absoluta/dev-services
ExecStart=/ruta/absoluta/uv run --locked dev-services panel
Restart=on-failure

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now dev-services.service
```

</details>

## Si ya usabas este repositorio

`setup` conserva tu `.env`. Si vienes de una versión que usaba `latest`, comprueba las versiones de tus bases existentes antes de ejecutar `setup` o `up`. Puedes indicar las imágenes compatibles en `POSTGRES_IMAGE`, `MYSQL_IMAGE` y `REDIS_IMAGE` dentro de `.env`. Para cambiar la versión mayor de una base existente, sigue el procedimiento de migración de su motor.

Si conservas claves de un Redis creado antes de añadir el volumen `/data` y AOF, expórtalas antes de recrear el contenedor.
