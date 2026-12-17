"""Ventas: desempeño por agencia, medios de pago y venta a la hora."""
from flask import Blueprint, jsonify, render_template

from ..db import query
from ..utils import FORMATO_ENTERO, FORMATO_MONEDA, FORMATO_PORCENTAJE, exportar_excel, rango_fechas

bp = Blueprint("ventas", __name__)

DIAS = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"]

AGENCIAS_SQL = """
SELECT a.nombre AS agencia,
       COUNT(*)                                                     AS tiquetes,
       SUM(t.valor)                                                 AS ingresos,
       ROUND(AVG(t.valor))                                          AS tiquete_promedio,
       ROUND(1.0 * SUM(t.medio_pago = 'EFECTIVO') / COUNT(*), 4)    AS participacion_efectivo
FROM tiquetes t JOIN agencias a ON a.id = t.agencia_id
WHERE t.fecha BETWEEN ? AND ?
GROUP BY a.id ORDER BY ingresos DESC
"""


def _agencias(desde, hasta):
    filas = query(AGENCIAS_SQL, (desde, hasta))
    total = sum(f["ingresos"] for f in filas) or 1
    for f in filas:
        f["participacion"] = round(f["ingresos"] / total, 4)
    return filas


@bp.get("/ventas")
def pagina():
    return render_template("ventas.html", titulo="Ventas")


@bp.get("/api/ventas")
def datos():
    desde, hasta = rango_fechas()

    medios = query(
        """SELECT medio_pago, COUNT(*) AS tiquetes, SUM(valor) AS ingresos
           FROM tiquetes WHERE fecha BETWEEN ? AND ?
           GROUP BY medio_pago ORDER BY ingresos DESC""",
        (desde, hasta),
    )

    # Venta a la hora: pasajes vendidos por día de la semana y hora de venta.
    celdas = query(
        """SELECT CAST(strftime('%w', fecha) AS INTEGER) AS dia,
                  CAST(substr(hora_venta, 1, 2) AS INTEGER) AS hora,
                  COUNT(*) AS tiquetes
           FROM tiquetes WHERE fecha BETWEEN ? AND ?
           GROUP BY dia, hora""",
        (desde, hasta),
    )
    horas = list(range(5, 21))
    matriz = {(c["dia"], c["hora"]): c["tiquetes"] for c in celdas}
    orden_dias = [1, 2, 3, 4, 5, 6, 0]  # lunes a domingo
    mapa_calor = [
        {"dia": DIAS[d], "valores": [{"hora": f"{h:02d}:00", "tiquetes": matriz.get((d, h), 0)}
                                     for h in horas]}
        for d in orden_dias
    ]

    return jsonify(
        periodo={"desde": desde, "hasta": hasta},
        agencias=_agencias(desde, hasta),
        medios_pago=medios,
        venta_hora=mapa_calor,
    )


@bp.get("/api/ventas/agencias.xlsx")
def exportar():
    desde, hasta = rango_fechas()
    columnas = [
        ("agencia", "Agencia", None),
        ("tiquetes", "Tiquetes", FORMATO_ENTERO),
        ("ingresos", "Ingresos", FORMATO_MONEDA),
        ("tiquete_promedio", "Tiquete promedio", FORMATO_MONEDA),
        ("participacion", "Participación", FORMATO_PORCENTAJE),
        ("participacion_efectivo", "% en efectivo", FORMATO_PORCENTAJE),
    ]
    return exportar_excel(f"ventas_agencias_{desde}_{hasta}.xlsx", "Ventas por agencia",
                          columnas, _agencias(desde, hasta))
