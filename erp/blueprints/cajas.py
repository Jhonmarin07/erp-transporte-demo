"""Cuadre de cajas por taquillero.

Compara lo vendido en efectivo (según los tiquetes) con lo que cada
taquillero entregó, y marca faltantes y sobrantes por día.
"""
from flask import Blueprint, jsonify, render_template

from ..db import query
from ..utils import FORMATO_MONEDA, exportar_excel, rango_fechas

bp = Blueprint("cajas", __name__)

CUADRE_SQL = """
WITH vendido AS (
    SELECT fecha, taquillero_id, SUM(valor) AS vendido
    FROM tiquetes
    WHERE medio_pago = 'EFECTIVO' AND fecha BETWEEN :desde AND :hasta
    GROUP BY fecha, taquillero_id
),
entregado AS (
    SELECT fecha, taquillero_id, SUM(valor) AS entregado
    FROM entregas_caja
    WHERE fecha BETWEEN :desde AND :hasta
    GROUP BY fecha, taquillero_id
)
SELECT v.fecha, tq.codigo AS taquillero, a.nombre AS agencia,
       v.vendido, COALESCE(e.entregado, 0) AS entregado
FROM vendido v
JOIN taquilleros tq ON tq.id = v.taquillero_id
JOIN agencias a ON a.id = tq.agencia_id
LEFT JOIN entregado e ON e.fecha = v.fecha AND e.taquillero_id = v.taquillero_id
ORDER BY v.fecha DESC, a.nombre, tq.codigo
"""


def estado_cuadre(diferencia: int) -> str:
    if diferencia == 0:
        return "CUADRA"
    return "FALTANTE" if diferencia < 0 else "SOBRANTE"


def cuadre(desde: str, hasta: str) -> list[dict]:
    filas = query(CUADRE_SQL, {"desde": desde, "hasta": hasta})
    for f in filas:
        f["diferencia"] = f["entregado"] - f["vendido"]
        f["estado"] = estado_cuadre(f["diferencia"])
    return filas


@bp.get("/cajas")
def pagina():
    return render_template("cajas.html", titulo="Cuadre de cajas")


@bp.get("/api/cajas/cuadre")
def datos():
    desde, hasta = rango_fechas()
    filas = cuadre(desde, hasta)

    por_taquillero = {}
    for f in filas:
        t = por_taquillero.setdefault(f["taquillero"], {
            "taquillero": f["taquillero"], "agencia": f["agencia"], "dias": 0,
            "vendido": 0, "entregado": 0, "faltantes": 0, "sobrantes": 0})
        t["dias"] += 1
        t["vendido"] += f["vendido"]
        t["entregado"] += f["entregado"]
        t["faltantes"] += f["estado"] == "FALTANTE"
        t["sobrantes"] += f["estado"] == "SOBRANTE"
    for t in por_taquillero.values():
        t["diferencia"] = t["entregado"] - t["vendido"]

    resumen = sorted(por_taquillero.values(), key=lambda t: t["diferencia"])
    novedades = [f for f in filas if f["estado"] != "CUADRA"]
    return jsonify(
        periodo={"desde": desde, "hasta": hasta},
        totales={
            "vendido": sum(f["vendido"] for f in filas),
            "entregado": sum(f["entregado"] for f in filas),
            "diferencia": sum(f["diferencia"] for f in filas),
            "cajas_revisadas": len(filas),
            "cajas_con_novedad": len(novedades),
        },
        por_taquillero=resumen,
        novedades=novedades,
    )


@bp.get("/api/cajas/novedades.xlsx")
def exportar():
    desde, hasta = rango_fechas()
    novedades = [f for f in cuadre(desde, hasta) if f["estado"] != "CUADRA"]
    columnas = [
        ("fecha", "Fecha", None), ("agencia", "Agencia", None), ("taquillero", "Taquillero", None),
        ("vendido", "Vendido en efectivo", FORMATO_MONEDA),
        ("entregado", "Entregado", FORMATO_MONEDA),
        ("diferencia", "Diferencia", FORMATO_MONEDA), ("estado", "Estado", None),
    ]
    return exportar_excel(f"novedades_caja_{desde}_{hasta}.xlsx", "Novedades de caja",
                          columnas, novedades)
