"""Simulador de operación de una empresa de transporte intermunicipal.

Genera datos 100 % ficticios pero coherentes entre sí (rutas, despachos,
pasajes vendidos, costos y entregas de caja) para que los reportes tengan
algo realista que mostrar. Con la misma semilla siempre genera lo mismo.
"""
import random
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta

from .aggregation import reconstruir_resumen
from .db import SCHEMA

# codigo, destino, km, tarifa, peaje por viaje
RUTAS = [
    ("MZL-CHI", "Chinchiná", 25, 7_500, 0),
    ("MZL-PEI", "Pereira", 54, 22_000, 11_000),
    ("MZL-ARM", "Armenia", 130, 38_000, 22_000),
    ("MZL-DOR", "La Dorada", 125, 42_000, 18_000),
    ("MZL-MED", "Medellín", 195, 75_000, 45_000),
    ("MZL-CLO", "Cali", 265, 72_000, 52_000),
    ("MZL-BOG", "Bogotá", 290, 95_000, 68_000),
]

# Flota por ruta: (código de ruta, tipo de vehículo, cantidad)
FLOTA = [
    ("MZL-CHI", "Microbús", 5),
    ("MZL-PEI", "Buseta", 6),
    ("MZL-ARM", "Buseta", 4),
    ("MZL-DOR", "Buseta", 3),
    ("MZL-MED", "Bus", 5),
    ("MZL-CLO", "Bus", 3),
    ("MZL-BOG", "Bus", 4),
]

TIPOS = {
    #            capacidad, combustible por km, conductor por día,
    #            mantenimiento preventivo, juego de llantas,
    #            administración y seguros por día, depreciación por día
    "Microbús": (16, 900, 140_000, 450_000, 2_400_000, 90_000, 120_000),
    "Buseta": (30, 1_400, 170_000, 800_000, 3_600_000, 140_000, 220_000),
    "Bus": (40, 2_100, 220_000, 1_300_000, 5_800_000, 210_000, 380_000),
}
COMISION_VENTA = 0.10  # comisión de agencias sobre el valor vendido

CORRECTIVOS = [
    ("Reparación sistema de frenos", 350_000, 1_200_000),
    ("Falla eléctrica", 150_000, 900_000),
    ("Suspensión y amortiguadores", 600_000, 2_500_000),
    ("Sistema de refrigeración", 300_000, 1_400_000),
    ("Cambio de embrague", 1_200_000, 3_200_000),
    ("Caja de cambios", 2_000_000, 6_500_000),
]

FACTOR_DIA = {0: 0.85, 1: 0.80, 2: 0.80, 3: 0.90, 4: 1.15, 5: 1.05, 6: 1.20}
OCUPACION_BASE = {"MZL-CHI": 0.72, "MZL-PEI": 0.70, "MZL-ARM": 0.66, "MZL-DOR": 0.60,
                  "MZL-MED": 0.74, "MZL-CLO": 0.64, "MZL-BOG": 0.70}
MEDIOS_PAGO = (["EFECTIVO"] * 65) + (["TARJETA"] * 20) + (["TRANSFERENCIA"] * 15)


def _salidas(km: float) -> list[tuple[str, str]]:
    """Horarios de salida de un vehículo en un día según la distancia."""
    if km <= 30:
        horas = ["05:40", "07:10", "08:40", "10:10", "12:40", "14:10", "16:40", "18:10"]
    elif km <= 60:
        horas = ["06:00", "08:00", "11:00", "13:00", "16:00", "18:00"]
    elif km <= 150:
        horas = ["06:30", "14:30"]
    else:
        horas = ["08:00"]
    return [(h, "IDA" if i % 2 == 0 else "REGRESO") for i, h in enumerate(horas)]


def _hora_venta(rng: random.Random, hora_salida: str) -> str:
    """Hora en que se vendió el pasaje.

    Una parte se compra con anticipación (a cualquier hora en que abren las
    taquillas) y el resto entre 3 horas y 5 minutos antes de la salida.
    """
    apertura = 5 * 60
    cierre = 20 * 60 + 59
    salida = datetime.strptime(hora_salida, "%H:%M")
    minuto_salida = salida.hour * 60 + salida.minute
    if rng.random() < 0.25:
        minuto = rng.randint(apertura, cierre)
    else:
        inicio = max(apertura, minuto_salida - 180)
        fin = max(inicio, minuto_salida - 5)
        minuto = rng.randint(inicio, fin)
    return f"{minuto // 60:02d}:{minuto % 60:02d}"


def generar(path: str, dias: int = 120, semilla: int = 42, hasta: date | None = None) -> dict:
    rng = random.Random(semilla)
    hasta = hasta or (date.today() - timedelta(days=1))
    desde = hasta - timedelta(days=dias - 1)

    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)

    # --- Catálogos -------------------------------------------------------
    rutas = {}
    for i, (codigo, destino, km, tarifa, peaje) in enumerate(RUTAS, start=1):
        rutas[codigo] = {"id": i, "km": km, "tarifa": tarifa, "peaje": peaje, "destino": destino}
        conn.execute("INSERT INTO rutas VALUES (?,?,?,?,?,?,?)",
                     (i, codigo, "Manizales", destino, km, tarifa, peaje))

    ciudades = ["Manizales"] + [r[1] for r in RUTAS]
    prefijo = {"Manizales": "MZL", **{destino: codigo[4:] for codigo, destino, *_ in RUTAS}}
    agencia_de = {}
    taquilleros_de = defaultdict(list)
    tq_id = 0
    for i, ciudad in enumerate(ciudades, start=1):
        agencia_de[ciudad] = i
        conn.execute("INSERT INTO agencias VALUES (?,?,?)", (i, f"Agencia {ciudad}", ciudad))
        for n in range(1, (4 if ciudad == "Manizales" else 2) + 1):
            tq_id += 1
            codigo = f"TQ-{prefijo[ciudad]}-{n:02d}"
            conn.execute("INSERT INTO taquilleros VALUES (?,?,?)", (tq_id, codigo, i))
            taquilleros_de[i].append(tq_id)

    vehiculos = []
    numero = 100
    for ruta_codigo, tipo, cantidad in FLOTA:
        for _ in range(cantidad):
            numero += 1
            vid = numero - 100
            modelo = rng.randint(2012, 2024)
            propiedad = "Flota propia" if rng.random() < 0.4 else "Afiliado"
            vehiculos.append({
                "id": vid, "tipo": tipo, "ruta": ruta_codigo, "modelo": modelo,
                "odometro": rng.uniform(0, 8_000), "km_llantas": rng.uniform(0, 45_000),
            })
            conn.execute("INSERT INTO vehiculos VALUES (?,?,?,?,?,?,?)",
                         (vid, str(numero), f"DMO{vid:03d}", tipo, TIPOS[tipo][0], modelo, propiedad))

    # --- Operación diaria ---------------------------------------------------
    viajes, tiquetes, costos = [], [], []
    efectivo = defaultdict(int)  # (fecha, taquillero) -> valor vendido en efectivo
    viaje_id = tiquete_id = 0

    for d in range(dias):
        dia = desde + timedelta(days=d)
        fecha = dia.isoformat()
        factor_dia = FACTOR_DIA[dia.weekday()]

        for v in vehiculos:
            if rng.random() < 0.08:  # día sin operar (pico y placa, revisión, descanso)
                continue
            ruta = rutas[v["ruta"]]
            (capacidad, costo_km, costo_conductor, costo_prev, costo_llantas,
             costo_admin, depreciacion) = TIPOS[v["tipo"]]
            salidas = _salidas(ruta["km"])
            if ruta["km"] > 150 and d % 2 == 1:  # rutas largas: un día va, otro vuelve
                salidas = [(salidas[0][0], "REGRESO")]

            km_dia = 0
            vendido_dia = 0
            for hora, sentido in salidas:
                viaje_id += 1
                km_dia += ruta["km"]
                viajes.append((viaje_id, fecha, hora, v["id"], ruta["id"], sentido, ruta["km"]))

                hora_factor = 1.1 if hora[:2] in ("06", "07", "16", "17", "18") else 1.0
                ocupacion = OCUPACION_BASE[v["ruta"]] * factor_dia * hora_factor + rng.gauss(0, 0.1)
                pasajeros = round(capacidad * min(1.0, max(0.15, ocupacion)))

                ciudad_venta = "Manizales" if sentido == "IDA" else ruta["destino"]
                agencia = agencia_de[ciudad_venta]
                for _ in range(pasajeros):
                    tiquete_id += 1
                    valor = ruta["tarifa"]
                    if rng.random() < 0.12:  # estudiante / adulto mayor
                        valor = round(valor * 0.85 / 100) * 100
                    vendido_dia += valor
                    medio = rng.choice(MEDIOS_PAGO)
                    taquillero = rng.choice(taquilleros_de[agencia])
                    tiquetes.append((tiquete_id, viaje_id, fecha, _hora_venta(rng, hora),
                                     agencia, taquillero, valor, medio))
                    if medio == "EFECTIVO":
                        efectivo[(fecha, taquillero)] += valor

            # Costos del día
            costos.append((fecha, v["id"], "Combustible", "OPERACION",
                           round(km_dia * costo_km * rng.gauss(1, 0.05)), None))
            if ruta["peaje"]:
                costos.append((fecha, v["id"], "Peajes", "OPERACION",
                               ruta["peaje"] * len(salidas), None))
            costos.append((fecha, v["id"], "Conductor", "OPERACION", costo_conductor, None))
            costos.append((fecha, v["id"], "Administración y seguros", "OPERACION", costo_admin, None))
            costos.append((fecha, v["id"], "Comisiones de venta", "OPERACION",
                           round(vendido_dia * COMISION_VENTA), None))
            costos.append((fecha, v["id"], "Depreciación", "OPERACION", depreciacion, None))

            v["odometro"] += km_dia
            v["km_llantas"] += km_dia
            if v["odometro"] >= 8_000:
                v["odometro"] -= 8_000
                costos.append((fecha, v["id"], "Mantenimiento", "PREVENTIVO",
                               round(costo_prev * rng.gauss(1, 0.08)), "Mantenimiento cada 8.000 km"))
            if v["km_llantas"] >= 45_000:
                v["km_llantas"] -= 45_000
                costos.append((fecha, v["id"], "Llantas", "PREVENTIVO",
                               round(costo_llantas * rng.gauss(1, 0.05)), "Cambio de juego de llantas"))
            prob_falla = 0.01 + (2026 - v["modelo"]) * 0.0025
            if rng.random() < prob_falla:
                descripcion, minimo, maximo = rng.choice(CORRECTIVOS)
                costos.append((fecha, v["id"], "Mantenimiento", "CORRECTIVO",
                               round(rng.uniform(minimo, maximo), -3), descripcion))

    # --- Entregas de caja (con algunos descuadres) --------------------------
    entregas = []
    for (fecha, taquillero), vendido in sorted(efectivo.items()):
        r = rng.random()
        if r < 0.07:
            entregado = vendido - round(rng.uniform(5_000, 120_000), -3)
        elif r < 0.10:
            entregado = vendido + round(rng.uniform(1_000, 20_000), -3)
        else:
            entregado = vendido
        entregas.append((fecha, taquillero, entregado))

    with conn:
        conn.executemany("INSERT INTO viajes VALUES (?,?,?,?,?,?,?)", viajes)
        conn.executemany("INSERT INTO tiquetes VALUES (?,?,?,?,?,?,?,?)", tiquetes)
        conn.executemany(
            "INSERT INTO costos (fecha, vehiculo_id, categoria, tipo, valor, descripcion) "
            "VALUES (?,?,?,?,?,?)", costos)
        conn.executemany(
            "INSERT INTO entregas_caja (fecha, taquillero_id, valor) VALUES (?,?,?)", entregas)

    stats = reconstruir_resumen(conn)
    stats.update({"viajes": len(viajes), "costos": len(costos), "entregas": len(entregas)})
    conn.close()
    return stats
