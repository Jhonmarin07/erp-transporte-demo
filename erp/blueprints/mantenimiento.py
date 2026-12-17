"""Mantenimiento: gasto preventivo vs. correctivo, costo por km y vehículos críticos."""
from flask import Blueprint, jsonify, render_template

from ..db import query
from ..utils import rango_fechas

bp = Blueprint("mantenimiento", __name__)

CATEGORIAS_MTTO = ("Mantenimiento", "Llantas")


@bp.get("/mantenimiento")
def pagina():
    return render_template("mantenimiento.html", titulo="Mantenimiento")


@bp.get("/api/mantenimiento")
def datos():
    desde, hasta = rango_fechas(dias_por_defecto=90)
    rango = {"desde": desde, "hasta": hasta}

    por_tipo = query(
        """SELECT tipo, COUNT(*) AS eventos, SUM(valor) AS valor
           FROM costos
           WHERE categoria IN ('Mantenimiento', 'Llantas') AND fecha BETWEEN :desde AND :hasta
           GROUP BY tipo""",
        rango,
    )
    mensual = query(
        """SELECT strftime('%Y-%m', fecha) AS mes,
                  SUM(CASE WHEN tipo = 'PREVENTIVO' THEN valor ELSE 0 END) AS preventivo,
                  SUM(CASE WHEN tipo = 'CORRECTIVO' THEN valor ELSE 0 END) AS correctivo
           FROM costos
           WHERE categoria IN ('Mantenimiento', 'Llantas') AND fecha BETWEEN :desde AND :hasta
           GROUP BY mes ORDER BY mes""",
        rango,
    )
    criticos = query(
        """SELECT ve.numero_interno, ve.placa, ve.tipo, ve.modelo,
                  SUM(c.valor) AS valor,
                  SUM(c.tipo = 'CORRECTIVO') AS correctivos,
                  (SELECT SUM(km) FROM resumen_vehiculo_dia r
                    WHERE r.vehiculo_id = ve.id AND r.fecha BETWEEN :desde AND :hasta) AS km
           FROM costos c JOIN vehiculos ve ON ve.id = c.vehiculo_id
           WHERE c.categoria IN ('Mantenimiento', 'Llantas') AND c.fecha BETWEEN :desde AND :hasta
           GROUP BY ve.id ORDER BY valor DESC LIMIT 10""",
        rango,
    )
    for f in criticos:
        f["costo_km"] = round(f["valor"] / f["km"]) if f["km"] else None

    cpk_por_tipo = query(
        """SELECT ve.tipo,
                  (SELECT SUM(c.valor) FROM costos c JOIN vehiculos v2 ON v2.id = c.vehiculo_id
                    WHERE v2.tipo = ve.tipo AND c.categoria IN ('Mantenimiento', 'Llantas')
                      AND c.fecha BETWEEN :desde AND :hasta) AS valor,
                  SUM(r.km) AS km
           FROM resumen_vehiculo_dia r JOIN vehiculos ve ON ve.id = r.vehiculo_id
           WHERE r.fecha BETWEEN :desde AND :hasta
           GROUP BY ve.tipo ORDER BY ve.tipo""",
        rango,
    )
    for f in cpk_por_tipo:
        f["valor"] = f["valor"] or 0
        f["costo_km"] = round(f["valor"] / f["km"]) if f["km"] else None

    ultimos_correctivos = query(
        """SELECT c.fecha, ve.numero_interno, ve.placa, c.descripcion, c.valor
           FROM costos c JOIN vehiculos ve ON ve.id = c.vehiculo_id
           WHERE c.tipo = 'CORRECTIVO' AND c.fecha BETWEEN :desde AND :hasta
           ORDER BY c.fecha DESC, c.valor DESC LIMIT 15""",
        rango,
    )

    return jsonify(
        periodo=rango,
        por_tipo=por_tipo,
        mensual=mensual,
        criticos=criticos,
        cpk_por_tipo=cpk_por_tipo,
        ultimos_correctivos=ultimos_correctivos,
    )
