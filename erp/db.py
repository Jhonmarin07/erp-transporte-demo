"""Acceso a datos: conexión SQLite por petición, esquema y utilidades de consulta.

En el sistema real la fuente es Oracle y SQLite funciona como caché local;
aquí SQLite hace las dos cosas para que el proyecto corra sin instalar nada.
"""
import sqlite3
from pathlib import Path

import click
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS rutas (
    id        INTEGER PRIMARY KEY,
    codigo    TEXT NOT NULL UNIQUE,
    origen    TEXT NOT NULL,
    destino   TEXT NOT NULL,
    km        REAL NOT NULL,
    tarifa    INTEGER NOT NULL,
    peaje     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS agencias (
    id      INTEGER PRIMARY KEY,
    nombre  TEXT NOT NULL,
    ciudad  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS taquilleros (
    id         INTEGER PRIMARY KEY,
    codigo     TEXT NOT NULL UNIQUE,
    agencia_id INTEGER NOT NULL REFERENCES agencias(id)
);

CREATE TABLE IF NOT EXISTS vehiculos (
    id             INTEGER PRIMARY KEY,
    numero_interno TEXT NOT NULL UNIQUE,
    placa          TEXT NOT NULL UNIQUE,
    tipo           TEXT NOT NULL,
    capacidad      INTEGER NOT NULL,
    modelo         INTEGER NOT NULL,
    propiedad      TEXT NOT NULL
);

-- Un viaje es una salida despachada (planilla): vehículo + ruta + hora.
CREATE TABLE IF NOT EXISTS viajes (
    id          INTEGER PRIMARY KEY,
    fecha       TEXT NOT NULL,
    hora_salida TEXT NOT NULL,
    vehiculo_id INTEGER NOT NULL REFERENCES vehiculos(id),
    ruta_id     INTEGER NOT NULL REFERENCES rutas(id),
    sentido     TEXT NOT NULL CHECK (sentido IN ('IDA', 'REGRESO')),
    km          REAL NOT NULL
);

-- Tabla transaccional grande: una fila por pasaje vendido.
CREATE TABLE IF NOT EXISTS tiquetes (
    id            INTEGER PRIMARY KEY,
    viaje_id      INTEGER NOT NULL REFERENCES viajes(id),
    fecha         TEXT NOT NULL,
    hora_venta    TEXT NOT NULL,
    agencia_id    INTEGER NOT NULL REFERENCES agencias(id),
    taquillero_id INTEGER NOT NULL REFERENCES taquilleros(id),
    valor         INTEGER NOT NULL,
    medio_pago    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS costos (
    id          INTEGER PRIMARY KEY,
    fecha       TEXT NOT NULL,
    vehiculo_id INTEGER NOT NULL REFERENCES vehiculos(id),
    categoria   TEXT NOT NULL,
    tipo        TEXT NOT NULL DEFAULT 'OPERACION',
    valor       INTEGER NOT NULL,
    descripcion TEXT
);

CREATE TABLE IF NOT EXISTS entregas_caja (
    id            INTEGER PRIMARY KEY,
    fecha         TEXT NOT NULL,
    taquillero_id INTEGER NOT NULL REFERENCES taquilleros(id),
    valor         INTEGER NOT NULL
);

-- Tabla pre-agregada: lo que consultan los tableros.
CREATE TABLE IF NOT EXISTS resumen_vehiculo_dia (
    fecha            TEXT NOT NULL,
    vehiculo_id      INTEGER NOT NULL,
    ruta_id          INTEGER NOT NULL,
    viajes           INTEGER NOT NULL,
    km               REAL NOT NULL,
    pasajeros        INTEGER NOT NULL,
    sillas_ofrecidas INTEGER NOT NULL,
    ingresos         INTEGER NOT NULL,
    PRIMARY KEY (fecha, vehiculo_id)
);

CREATE INDEX IF NOT EXISTS ix_viajes_fecha        ON viajes(fecha);
CREATE INDEX IF NOT EXISTS ix_tiquetes_fecha      ON tiquetes(fecha);
CREATE INDEX IF NOT EXISTS ix_tiquetes_viaje      ON tiquetes(viaje_id);
CREATE INDEX IF NOT EXISTS ix_tiquetes_taquillero ON tiquetes(taquillero_id, fecha);
CREATE INDEX IF NOT EXISTS ix_costos_fecha        ON costos(fecha, vehiculo_id);
CREATE INDEX IF NOT EXISTS ix_entregas_fecha      ON entregas_caja(fecha, taquillero_id);
CREATE INDEX IF NOT EXISTS ix_resumen_ruta        ON resumen_vehiculo_dia(ruta_id, fecha);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql: str, params=(), one: bool = False):
    """Ejecuta una consulta parametrizada y devuelve diccionarios."""
    rows = [dict(r) for r in get_db().execute(sql, params).fetchall()]
    if one:
        return rows[0] if rows else None
    return rows


@click.command("seed")
@click.option("--dias", default=None, type=int, help="Días de operación a simular.")
def seed_command(dias):
    """Borra la base y la vuelve a generar con datos ficticios."""
    from .seed import generar

    path = Path(current_app.config["DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    stats = generar(str(path), dias=dias or current_app.config["SEED_DIAS"],
                    semilla=current_app.config["SEED"])
    click.echo(f"Base generada en {path}")
    for clave, valor in stats.items():
        click.echo(f"  {clave}: {valor:,}")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(seed_command)

    path = Path(app.config["DATABASE"])
    if app.config.get("AUTO_SEED", True) and not path.exists():
        from .seed import generar

        path.parent.mkdir(parents=True, exist_ok=True)
        generar(str(path), dias=app.config["SEED_DIAS"], semilla=app.config["SEED"])
