"""Pruebas de los endpoints y de las reglas de negocio de cada módulo."""
from io import BytesIO

import pytest
from openpyxl import load_workbook

from erp.blueprints.cajas import estado_cuadre
from erp.blueprints.flota import calcular_indicadores


@pytest.mark.parametrize("ruta", ["/", "/ventas", "/flota", "/mantenimiento", "/cajas"])
def test_paginas_cargan(client, ruta):
    resp = client.get(ruta)
    assert resp.status_code == 200
    assert b"ERP" in resp.data


def test_dashboard_kpis(client):
    d = client.get("/api/dashboard").get_json()
    assert d["periodo"]["hasta"] == "2026-06-30"
    assert d["kpis"]["ingresos"] > 0
    assert 0 < d["kpis"]["ocupacion"] <= 1
    assert sum(r["ingresos"] for r in d["por_ruta"]) == d["kpis"]["ingresos"]
    assert sum(r["ingresos"] for r in d["serie_diaria"]) == d["kpis"]["ingresos"]


def test_filtro_de_fechas(client):
    d = client.get("/api/dashboard?desde=2026-06-28&hasta=2026-06-30").get_json()
    assert [r["fecha"] for r in d["serie_diaria"]] == ["2026-06-28", "2026-06-29", "2026-06-30"]


@pytest.mark.parametrize("query", ["desde=ayer", "hasta=2026-13-01", "desde=2026-06-30&hasta=2026-06-01"])
def test_fechas_invalidas_devuelven_400(client, query):
    resp = client.get(f"/api/dashboard?{query}")
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_ventas(client):
    d = client.get("/api/ventas").get_json()
    assert abs(sum(a["participacion"] for a in d["agencias"]) - 1) < 0.001
    assert len(d["venta_hora"]) == 7
    assert {m["medio_pago"] for m in d["medios_pago"]} <= {"EFECTIVO", "TARJETA", "TRANSFERENCIA"}


def test_rentabilidad_totales_cuadran(client):
    d = client.get("/api/flota/rentabilidad").get_json()
    assert d["totales"]["ingresos"] == sum(v["ingresos"] for v in d["vehiculos"])
    assert d["totales"]["utilidad"] == d["totales"]["ingresos"] - d["totales"]["costo_total"]
    t = d["totales"]
    componentes = ("combustible", "peajes", "conductor", "mantenimiento",
                   "administracion", "comisiones", "depreciacion")
    assert sum(t[c] for c in componentes) == t["costo_total"]
    utilidades = [v["utilidad"] for v in d["vehiculos"]]
    assert utilidades == sorted(utilidades, reverse=True)


def test_rentabilidad_filtra_por_tipo(client):
    d = client.get("/api/flota/rentabilidad?tipo=Bus").get_json()
    assert d["vehiculos"] and all(v["tipo"] == "Bus" for v in d["vehiculos"])


def test_calcular_indicadores():
    fila = calcular_indicadores({"ingresos": 1000, "costo_total": 750, "pasajeros": 30,
                                 "sillas": 40, "km": 10})
    assert fila["utilidad"] == 250
    assert fila["margen"] == 0.25
    assert fila["ocupacion"] == 0.75
    assert fila["costo_km"] == 75


def test_calcular_indicadores_sin_operacion():
    fila = calcular_indicadores({"ingresos": 0, "costo_total": 0, "pasajeros": 0,
                                 "sillas": 0, "km": 0})
    assert fila["margen"] is None and fila["costo_km"] is None


def test_mantenimiento(client):
    d = client.get("/api/mantenimiento").get_json()
    assert {p["tipo"] for p in d["por_tipo"]} <= {"PREVENTIVO", "CORRECTIVO"}
    assert len(d["criticos"]) <= 10


@pytest.mark.parametrize("diferencia, esperado", [(0, "CUADRA"), (-5000, "FALTANTE"), (2000, "SOBRANTE")])
def test_estado_cuadre(diferencia, esperado):
    assert estado_cuadre(diferencia) == esperado


def test_cuadre_de_cajas(client):
    d = client.get("/api/cajas/cuadre").get_json()
    t = d["totales"]
    assert t["diferencia"] == t["entregado"] - t["vendido"]
    assert t["cajas_con_novedad"] == len(d["novedades"])
    assert all(n["estado"] != "CUADRA" for n in d["novedades"])


@pytest.mark.parametrize("url", ["/api/flota/rentabilidad.xlsx", "/api/ventas/agencias.xlsx",
                                 "/api/cajas/novedades.xlsx"])
def test_exportaciones_excel(client, url):
    resp = client.get(url)
    assert resp.status_code == 200
    libro = load_workbook(BytesIO(resp.data))
    hoja = libro.active
    assert hoja.max_row >= 2
    assert hoja["A1"].font.bold
