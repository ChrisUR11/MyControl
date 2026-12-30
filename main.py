"""Punto de entrada principal de MyControl.

Ejecutar localmente con:
    python main.py
"""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import FileResponse, JSONResponse
from nicegui import app, ui

from app.config import (
    APP_HOST,
    APP_NAME,
    APP_PORT,
    APP_RELOAD,
    APP_STORAGE_SECRET,
    BASE_DIR,
)
from app.pages.auth import register_auth_page
from app.pages.dashboard import register_dashboard_page
from app.pages.expenses import register_expenses_page
from app.pages.fixed_expenses import register_fixed_expenses_page
from app.pages.income import register_income_page
from app.pages.predictions import register_predictions_page
from app.pages.settings import register_settings_page
from app.pages.trends import register_trends_page

STATIC_DIR: Path = BASE_DIR / "static"

# Archivos estáticos (manifest.json, íconos PNG/SVG, etc.)
app.add_static_files("/static", str(STATIC_DIR))


@app.get("/sw.js")
def service_worker() -> FileResponse:
    """Sirve el Service Worker desde la raíz para que controle toda la PWA."""
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


@app.get("/healthz")
def healthcheck() -> JSONResponse:
    """Ruta ligera de verificación de salud para el servidor en la nube."""
    return JSONResponse({"status": "ok"})


# Registrar todas las páginas de la aplicación
register_auth_page()
register_dashboard_page()
register_expenses_page()
register_income_page()
register_fixed_expenses_page()
register_trends_page()
register_predictions_page()
register_settings_page()


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title=APP_NAME,
        host=APP_HOST,
        port=APP_PORT,
        reload=APP_RELOAD,
        storage_secret=APP_STORAGE_SECRET,
        favicon=STATIC_DIR / "icons" / "icon.svg",
    )
