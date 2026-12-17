"""Pruebas de integridad: la tabla resumen debe cuadrar al peso con los tiquetes."""
from erp.db import connect
from erp.seed import generar


def test_resumen_cuadra_con_tiquetes(base_de_datos):
    conn = connect(base_de_datos)
    ingresos_tiquetes, pasajeros = conn.execute(
        "SELECT SUM(valor), COUNT(*) FROM tiquetes").fetchone()
    ingresos_resumen, pasajeros_resumen = conn.execute(
        "SELECT SUM(ingresos), SUM(pasajeros) FROM resumen_vehiculo_dia").fetchone()
    conn.close()
    assert ingresos_tiquetes == ingresos_resumen
    assert pasajeros == pasajeros_resumen


def test_resumen_reduce_filas(base_de_datos):
    conn = connect(base_de_datos)
    tiquetes = conn.execute("SELECT COUNT(*) FROM tiquetes").fetchone()[0]
    resumen = conn.execute("SELECT COUNT(*) FROM resumen_vehiculo_dia").fetchone()[0]
    conn.close()
    assert tiquetes / resumen > 20


def test_ningun_viaje_supera_la_capacidad(base_de_datos):
    conn = connect(base_de_datos)
    excedidos = conn.execute(
        """SELECT COUNT(*) FROM (
               SELECT v.id FROM viajes v
               JOIN vehiculos ve ON ve.id = v.vehiculo_id
               JOIN tiquetes t ON t.viaje_id = v.id
               GROUP BY v.id HAVING COUNT(*) > MAX(ve.capacidad))""").fetchone()[0]
    conn.close()
    assert excedidos == 0


def test_codigos_de_taquillero_limpios(base_de_datos):
    conn = connect(base_de_datos)
    codigos = [r[0] for r in conn.execute("SELECT codigo FROM taquilleros")]
    conn.close()
    assert codigos and all(" " not in c and len(c.split("-")) == 3 for c in codigos)


def test_simulador_es_reproducible(tmp_path):
    from datetime import date

    a = generar(str(tmp_path / "a.db"), dias=3, semilla=1, hasta=date(2026, 1, 31))
    b = generar(str(tmp_path / "b.db"), dias=3, semilla=1, hasta=date(2026, 1, 31))
    assert a == b
