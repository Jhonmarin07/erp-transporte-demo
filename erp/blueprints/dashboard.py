"""Resumen gerencial: indicadores del periodo, tendencia diaria y ventas por ruta."""
from flask import Blueprint, jsonify, render_template

from ..aggregation import estadisticas
from ..db import get_db, query
from ..utils import periodo_anterior, rango_fechas, variacion

bp = Blueprint("dashboard", __name__)

KPI_SQL = """
SELECT COALESCE(SUM(ingresos), 0)         AS ingresos,
       COALESCE(SUM(pasajeros), 0)        AS pasajeros,
       COALESCE(SUM(viajes), 0)           AS viajes,
       COALESCE(SUM(km), 0)               AS km,
       COALESCE(SUM(sillas_ofrecidas), 0) AS sillas,
       COUNT(DISTINCT vehiculo_id)        AS vehiculos_activos
FROM resumen_vehiculo_dia
WHERE fecha BETWEEN ? AND ?
"""


def _kpis(desde: str, hasta: str) -> dict:
    k = query(KPI_SQL, (desde, hasta), one=True)
    k["ocupacion"] = round(k["pasajeros"] / k["sillas"], 4) if k["sillas"] else 0
    k["ingreso_por_km"] = round(k["ingresos"] / k["km"]) if k["km"] else 0
    return k


@bp.get("/")
def pagina():
    return render_template("dashboard.html", titulo="Resumen gerencial")


@bp.get("/api/dashboard")
def datos():
    desde, hasta = rango_fechas()
    actual = _kpis(desde, hasta)
    anterior = _kpis(*periodo_anterior(desde, hasta))

    serie = query(
        """SELECT fecha, SUM(ingresos) AS ingresos, SUM(pasajeros) AS pasajeros,
                  ROUND(1.0 * SUM(pasajeros) / SUM(sillas_ofrecidas), 4) AS ocupacion
           FROM resumen_vehiculo_dia WHERE fecha BETWEEN ? AND ?
           GROUP BY fecha ORDER BY fecha""",
        (desde, hasta),
    )
    por_ruta = query(
        """SELECT ru.codigo, ru.destino, SUM(r.ingresos) AS ingresos, SUM(r.pasajeros) AS pasajeros,
                  SUM(r.viajes) AS viajes,
                  ROUND(1.0 * SUM(r.pasajeros) / SUM(r.sillas_ofrecidas), 4) AS ocupacion
           FROM resumen_vehiculo_dia r JOIN rutas ru ON ru.id = r.ruta_id
           WHERE r.fecha BETWEEN ? AND ?
           GROUP BY ru.id ORDER BY ingresos DESC""",
        (desde, hasta),
    )
    limites = query("SELECT MIN(fecha) AS minima, MAX(fecha) AS maxima FROM resumen_vehiculo_dia",
                    one=True)

    return jsonify(
        periodo={"desde": desde, "hasta": hasta, **limites},
        kpis=actual,
        variacion={c: variacion(actual[c], anterior[c])
                   for c in ("ingresos", "pasajeros", "viajes", "ocupacion")},
        serie_diaria=serie,
        por_ruta=por_ruta,
        optimizacion=estadisticas(get_db()),
    )
