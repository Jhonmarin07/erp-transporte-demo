"""Rentabilidad por vehículo (estado de resultados de cada bus).

Cruza los ingresos de la tabla resumen con los costos registrados
(combustible, peajes, conductor, mantenimiento y llantas) para obtener
utilidad, margen, ocupación y costo por kilómetro de cada vehículo.
"""
from flask import Blueprint, jsonify, render_template, request

from ..db import query
from ..utils import FORMATO_ENTERO, FORMATO_MONEDA, FORMATO_PORCENTAJE, exportar_excel, rango_fechas

bp = Blueprint("flota", __name__)

RENTABILIDAD_SQL = """
WITH r AS (
    SELECT vehiculo_id, MIN(ruta_id) AS ruta_id, COUNT(*) AS dias_operados,
           SUM(viajes) AS viajes, SUM(km) AS km, SUM(pasajeros) AS pasajeros,
           SUM(sillas_ofrecidas) AS sillas, SUM(ingresos) AS ingresos
    FROM resumen_vehiculo_dia
    WHERE fecha BETWEEN :desde AND :hasta
    GROUP BY vehiculo_id
),
c AS (
    SELECT vehiculo_id,
           SUM(CASE WHEN categoria = 'Combustible' THEN valor ELSE 0 END)          AS combustible,
           SUM(CASE WHEN categoria = 'Peajes' THEN valor ELSE 0 END)               AS peajes,
           SUM(CASE WHEN categoria = 'Conductor' THEN valor ELSE 0 END)            AS conductor,
           SUM(CASE WHEN categoria IN ('Mantenimiento', 'Llantas') THEN valor ELSE 0 END)
                                                                                   AS mantenimiento,
           SUM(CASE WHEN categoria = 'Administración y seguros' THEN valor ELSE 0 END)
                                                                                   AS administracion,
           SUM(CASE WHEN categoria = 'Comisiones de venta' THEN valor ELSE 0 END)  AS comisiones,
           SUM(CASE WHEN categoria = 'Depreciación' THEN valor ELSE 0 END)         AS depreciacion,
           SUM(valor)                                                              AS costo_total
    FROM costos
    WHERE fecha BETWEEN :desde AND :hasta
    GROUP BY vehiculo_id
)
SELECT ve.id, ve.numero_interno, ve.placa, ve.tipo, ve.propiedad, ve.modelo,
       ru.codigo AS ruta, ru.destino,
       COALESCE(r.dias_operados, 0) AS dias_operados, COALESCE(r.viajes, 0) AS viajes,
       COALESCE(r.km, 0) AS km, COALESCE(r.pasajeros, 0) AS pasajeros,
       COALESCE(r.sillas, 0) AS sillas, COALESCE(r.ingresos, 0) AS ingresos,
       COALESCE(c.combustible, 0) AS combustible, COALESCE(c.peajes, 0) AS peajes,
       COALESCE(c.conductor, 0) AS conductor, COALESCE(c.mantenimiento, 0) AS mantenimiento,
       COALESCE(c.administracion, 0) AS administracion, COALESCE(c.comisiones, 0) AS comisiones,
       COALESCE(c.depreciacion, 0) AS depreciacion,
       COALESCE(c.costo_total, 0) AS costo_total
FROM vehiculos ve
LEFT JOIN r ON r.vehiculo_id = ve.id
LEFT JOIN c ON c.vehiculo_id = ve.id
LEFT JOIN rutas ru ON ru.id = r.ruta_id
WHERE (:tipo = '' OR ve.tipo = :tipo)
  AND (:propiedad = '' OR ve.propiedad = :propiedad)
"""


def calcular_indicadores(fila: dict) -> dict:
    """Agrega utilidad, margen, ocupación y valores por km a una fila de vehículo."""
    fila["utilidad"] = fila["ingresos"] - fila["costo_total"]
    fila["margen"] = round(fila["utilidad"] / fila["ingresos"], 4) if fila["ingresos"] else None
    fila["ocupacion"] = round(fila["pasajeros"] / fila["sillas"], 4) if fila["sillas"] else None
    fila["ingreso_km"] = round(fila["ingresos"] / fila["km"]) if fila["km"] else None
    fila["costo_km"] = round(fila["costo_total"] / fila["km"]) if fila["km"] else None
    return fila


def rentabilidad(desde: str, hasta: str, tipo: str = "", propiedad: str = "") -> list[dict]:
    filas = query(RENTABILIDAD_SQL,
                  {"desde": desde, "hasta": hasta, "tipo": tipo, "propiedad": propiedad})
    filas = [calcular_indicadores(f) for f in filas]
    return sorted(filas, key=lambda f: f["utilidad"], reverse=True)


@bp.get("/flota")
def pagina():
    return render_template("flota.html", titulo="Rentabilidad por vehículo")


@bp.get("/api/flota/rentabilidad")
def datos():
    desde, hasta = rango_fechas()
    tipo = request.args.get("tipo", "")
    propiedad = request.args.get("propiedad", "")
    filas = rentabilidad(desde, hasta, tipo, propiedad)

    claves = ("ingresos", "combustible", "peajes", "conductor", "mantenimiento",
              "administracion", "comisiones", "depreciacion",
              "costo_total", "km", "pasajeros", "sillas", "viajes")
    totales = calcular_indicadores({k: sum(f[k] for f in filas) for k in claves})

    por_tipo = {}
    for f in filas:
        t = por_tipo.setdefault(f["tipo"], {"tipo": f["tipo"], "vehiculos": 0, "ingresos": 0,
                                             "costo_total": 0, "km": 0})
        t["vehiculos"] += 1
        t["ingresos"] += f["ingresos"]
        t["costo_total"] += f["costo_total"]
        t["km"] += f["km"]
    for t in por_tipo.values():
        t["costo_km"] = round(t["costo_total"] / t["km"]) if t["km"] else None
        t["margen"] = round((t["ingresos"] - t["costo_total"]) / t["ingresos"], 4) if t["ingresos"] else None

    return jsonify(
        periodo={"desde": desde, "hasta": hasta},
        filtros={"tipo": tipo, "propiedad": propiedad},
        totales=totales,
        por_tipo=list(por_tipo.values()),
        vehiculos=filas,
    )


@bp.get("/api/flota/rentabilidad.xlsx")
def exportar():
    desde, hasta = rango_fechas()
    filas = rentabilidad(desde, hasta, request.args.get("tipo", ""),
                         request.args.get("propiedad", ""))
    columnas = [
        ("numero_interno", "Vehículo", None), ("placa", "Placa", None), ("tipo", "Tipo", None),
        ("propiedad", "Propiedad", None), ("ruta", "Ruta", None),
        ("viajes", "Viajes", FORMATO_ENTERO), ("km", "Km", FORMATO_ENTERO),
        ("pasajeros", "Pasajeros", FORMATO_ENTERO), ("ocupacion", "Ocupación", FORMATO_PORCENTAJE),
        ("ingresos", "Ingresos", FORMATO_MONEDA), ("combustible", "Combustible", FORMATO_MONEDA),
        ("peajes", "Peajes", FORMATO_MONEDA), ("conductor", "Conductor", FORMATO_MONEDA),
        ("mantenimiento", "Mantenimiento", FORMATO_MONEDA),
        ("administracion", "Administración y seguros", FORMATO_MONEDA),
        ("comisiones", "Comisiones", FORMATO_MONEDA),
        ("depreciacion", "Depreciación", FORMATO_MONEDA),
        ("costo_total", "Costo total", FORMATO_MONEDA), ("utilidad", "Utilidad", FORMATO_MONEDA),
        ("margen", "Margen", FORMATO_PORCENTAJE), ("costo_km", "Costo por km", FORMATO_MONEDA),
    ]
    return exportar_excel(f"rentabilidad_vehiculos_{desde}_{hasta}.xlsx", "Rentabilidad",
                          columnas, filas)
