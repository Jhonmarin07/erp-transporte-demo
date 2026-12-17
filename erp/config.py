"""Configuración de la aplicación.

Todo se puede cambiar con variables de entorno, así la misma base de código
sirve para desarrollo, pruebas y un servidor con Waitress.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "solo-para-la-demo")
    DATABASE = os.environ.get("ERP_DB", str(BASE_DIR / "instance" / "erp_demo.db"))
    # Días de operación que genera el simulador de datos la primera vez.
    SEED_DIAS = int(os.environ.get("ERP_SEED_DIAS", "120"))
    SEED = int(os.environ.get("ERP_SEED", "42"))
    # Si la base no existe, se crea y se llena con datos ficticios al arrancar.
    AUTO_SEED = os.environ.get("ERP_AUTO_SEED", "1") == "1"
    JSON_SORT_KEYS = False
