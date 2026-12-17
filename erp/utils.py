"""Utilidades compartidas por los Blueprints: filtros de fecha y exportación a Excel."""
from datetime import date, timedelta
from io import BytesIO

from flask import abort, request, send_file
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .db import query

FORMATO_MONEDA = '"$"#,##0'
FORMATO_ENTERO = "#,##0"
FORMATO_PORCENTAJE = "0.0%"


def _fecha(valor: str, nombre: str) -> date:
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        abort(400, description=f"El parámetro '{nombre}' debe tener formato AAAA-MM-DD.")


def rango_fechas(dias_por_defecto: int = 30) -> tuple[str, str]:
    """Lee ?desde=&hasta= de la URL. Por defecto: los últimos 30 días con datos."""
    limites = query("SELECT MIN(fecha) AS minima, MAX(fecha) AS maxima FROM resumen_vehiculo_dia",
                    one=True)
    maxima = limites["maxima"] or date.today().isoformat()

    hasta = _fecha(request.args.get("hasta") or maxima, "hasta")
    if request.args.get("desde"):
        desde = _fecha(request.args["desde"], "desde")
    else:
        desde = hasta - timedelta(days=dias_por_defecto - 1)
    if desde > hasta:
        abort(400, description="'desde' no puede ser posterior a 'hasta'.")
    return desde.isoformat(), hasta.isoformat()


def periodo_anterior(desde: str, hasta: str) -> tuple[str, str]:
    """Periodo de igual duración inmediatamente anterior (para comparar)."""
    d, h = date.fromisoformat(desde), date.fromisoformat(hasta)
    duracion = (h - d).days + 1
    return (d - timedelta(days=duracion)).isoformat(), (d - timedelta(days=1)).isoformat()


def variacion(actual: float, anterior: float) -> float | None:
    if not anterior:
        return None
    return round((actual - anterior) / anterior, 4)


def exportar_excel(nombre: str, hoja: str, columnas: list[tuple], filas: list[dict]):
    """Genera un .xlsx con encabezado, formatos numéricos y anchos ajustados.

    columnas: lista de (clave, título, formato) donde formato puede ser None.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = hoja[:31]

    encabezado = PatternFill("solid", fgColor="1F3A5F")
    for col, (_, titulo, _) in enumerate(columnas, start=1):
        celda = ws.cell(row=1, column=col, value=titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = encabezado
        celda.alignment = Alignment(horizontal="center", vertical="center")

    for fila_n, fila in enumerate(filas, start=2):
        for col, (clave, _, formato) in enumerate(columnas, start=1):
            celda = ws.cell(row=fila_n, column=col, value=fila.get(clave))
            if formato:
                celda.number_format = formato

    for col, (clave, titulo, _) in enumerate(columnas, start=1):
        ancho = max([len(str(titulo))] + [len(str(f.get(clave, ""))) for f in filas[:500]])
        ws.column_dimensions[get_column_letter(col)].width = min(max(ancho + 2, 10), 45)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    salida = BytesIO()
    wb.save(salida)
    salida.seek(0)
    return send_file(
        salida,
        as_attachment=True,
        download_name=nombre,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
