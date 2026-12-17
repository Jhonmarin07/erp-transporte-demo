"""Pre-agregación de datos.

Los tableros no leen la tabla de tiquetes (cientos de miles de filas):
leen `resumen_vehiculo_dia`, que tiene una fila por vehículo y día.
Es la misma idea que en el sistema real redujo una consulta de ~139.000 filas
a ~1.400 y bajó los tiempos de carga de los reportes.
"""
import sqlite3

RECONSTRUIR_SQL = """
INSERT INTO resumen_vehiculo_dia
    (fecha, vehiculo_id, ruta_id, viajes, km, pasajeros, sillas_ofrecidas, ingresos)
SELECT v.fecha,
       v.vehiculo_id,
       MIN(v.ruta_id),
       COUNT(*),
       SUM(v.km),
       COALESCE(SUM(t.pasajeros), 0),
       SUM(ve.capacidad),
       COALESCE(SUM(t.ingresos), 0)
FROM viajes v
JOIN vehiculos ve ON ve.id = v.vehiculo_id
LEFT JOIN (
    SELECT viaje_id, COUNT(*) AS pasajeros, SUM(valor) AS ingresos
    FROM tiquetes
    GROUP BY viaje_id
) t ON t.viaje_id = v.id
GROUP BY v.fecha, v.vehiculo_id
"""


def reconstruir_resumen(conn: sqlite3.Connection) -> dict:
    """Recalcula la tabla resumen completa dentro de una transacción."""
    with conn:
        conn.execute("DELETE FROM resumen_vehiculo_dia")
        conn.execute(RECONSTRUIR_SQL)
    return estadisticas(conn)


def estadisticas(conn: sqlite3.Connection) -> dict:
    filas_tiquetes = conn.execute("SELECT COUNT(*) FROM tiquetes").fetchone()[0]
    filas_resumen = conn.execute("SELECT COUNT(*) FROM resumen_vehiculo_dia").fetchone()[0]
    factor = round(filas_tiquetes / filas_resumen, 1) if filas_resumen else 0
    return {
        "filas_tiquetes": filas_tiquetes,
        "filas_resumen": filas_resumen,
        "factor_reduccion": factor,
    }
