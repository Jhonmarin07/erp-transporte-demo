# ERP de transporte — Demo de reportes

![Pruebas](https://github.com/Jhonmarin07/erp-transporte-demo/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite)

Aplicación web de **reportes gerenciales para una empresa de transporte intermunicipal**:
ventas de tiquetes, rentabilidad por vehículo, mantenimiento y cuadre de cajas.

> **Sobre este repositorio.** Es una versión de demostración, escrita desde cero, de un ERP
> que desarrollé y mantengo en producción para una empresa de transporte de pasajeros en
> Manizales (Colombia). El código del sistema real es privado y trabaja sobre Oracle 19c;
> aquí uso SQLite y un **simulador con datos 100 % ficticios** (rutas, buses, tiquetes y
> costos inventados) para que cualquiera pueda ejecutarlo y revisar el código.

![Resumen gerencial](docs/capturas/01-resumen-gerencial.jpg)

## Qué resuelve

En la empresa, la información estaba en el sistema de tiquetería y en hojas de Excel. Cada
informe se armaba a mano. Este tipo de herramienta concentra los datos y responde en segundos
las preguntas del día a día:

| Módulo | Pregunta que responde |
|---|---|
| **Resumen gerencial** | ¿Cuánto vendimos, cuántos pasajeros movimos y cómo vamos frente al periodo anterior? |
| **Ventas** | ¿Qué agencias venden más, con qué medio de pago y a qué horas hay más demanda? |
| **Rentabilidad por vehículo** | ¿Qué buses dejan utilidad y cuáles pierden plata? ¿Cuánto cuesta cada km? |
| **Mantenimiento** | ¿Cuánto se va en preventivo vs. correctivo? ¿Qué vehículos son críticos? |
| **Cuadre de cajas** | ¿Qué taquillero entregó menos (o más) de lo que vendió en efectivo, y qué día? |

Cada tabla importante se puede **exportar a Excel** con formato listo para entregar.

## Capturas

| Rentabilidad por vehículo | Cuadre de cajas |
|---|---|
| ![Rentabilidad](docs/capturas/03-rentabilidad-vehiculos.jpg) | ![Cajas](docs/capturas/05-cuadre-cajas.jpg) |

| Ventas y venta a la hora | Mantenimiento |
|---|---|
| ![Ventas](docs/capturas/02-ventas.jpg) | ![Mantenimiento](docs/capturas/04-mantenimiento.jpg) |

## Decisiones técnicas

- **Tabla pre-agregada.** Los tableros no recorren la tabla de tiquetes (≈200.000 filas
  en la demo). Leen `resumen_vehiculo_dia`, con una fila por vehículo y día (≈3.300 filas,
  unas **60 veces menos**), que se reconstruye con un solo `INSERT … SELECT`. El resumen
  gerencial responde en ~6 ms. En el sistema real esta misma idea redujo una consulta de
  139.000 filas a ~1.400.
- **Totales que cuadran al peso.** Hay pruebas que verifican que el resumen suma exactamente
  lo mismo que los tiquetes, que los costos por categoría suman el costo total y que ningún
  viaje vende más sillas que la capacidad del vehículo.
- **Flask con Blueprints.** Cada área del negocio es un módulo independiente
  (`erp/blueprints/`), con sus páginas y su API JSON.
- **SQL parametrizado.** Todas las consultas usan parámetros (nada de concatenar texto) y las
  fechas se validan: un parámetro inválido devuelve `400` con un mensaje claro.
- **Sin frameworks en el frontend.** HTML, CSS y JavaScript sencillo con
  [ApexCharts](https://apexcharts.com/) para las gráficas.
- **Producción con Waitress.** `python run.py` levanta un servidor WSGI apto para Windows,
  igual que en el sistema real.
- **Datos reproducibles.** El simulador usa una semilla fija: con la misma semilla siempre
  genera los mismos datos.

## Cómo ejecutarlo

Requisitos: Python 3.11 o superior.

```bash
git clone https://github.com/Jhonmarin07/erp-transporte-demo.git
cd erp-transporte-demo
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Abre <http://127.0.0.1:5000>. La primera vez se genera la base de datos con 120 días de
operación ficticia (tarda unos segundos).

Para volver a generar los datos:

```bash
flask --app run seed --dias 180
```

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Las pruebas corren automáticamente en GitHub Actions con Python 3.11, 3.12 y 3.13.

## Estructura

```
erp-transporte-demo/
├── run.py                  # Punto de entrada (Waitress o modo desarrollo)
├── erp/
│   ├── __init__.py         # create_app(): configuración y registro de Blueprints
│   ├── config.py           # Configuración por variables de entorno
│   ├── db.py               # Esquema SQL, conexión y comando `flask seed`
│   ├── aggregation.py      # Reconstrucción de la tabla pre-agregada
│   ├── seed.py             # Simulador de operación (datos ficticios)
│   ├── utils.py            # Filtros de fecha y exportación a Excel
│   ├── blueprints/         # dashboard, ventas, flota, mantenimiento, cajas
│   ├── templates/          # Plantillas Jinja2
│   └── static/             # CSS y JavaScript
├── tests/                  # Pruebas con pytest
└── docs/capturas/          # Imágenes del README
```

## API

Todas las rutas aceptan `?desde=AAAA-MM-DD&hasta=AAAA-MM-DD` (por defecto, los últimos 30 días
con datos).

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/dashboard` | Indicadores, variación vs. periodo anterior, serie diaria y ventas por ruta |
| GET | `/api/ventas` | Ventas por agencia, medios de pago y matriz de venta a la hora |
| GET | `/api/flota/rentabilidad` | Estado de resultados por vehículo (`?tipo=` y `?propiedad=` opcionales) |
| GET | `/api/mantenimiento` | Preventivo vs. correctivo, costo por km y vehículos críticos |
| GET | `/api/cajas/cuadre` | Cuadre por taquillero y novedades de caja |
| GET | `/api/flota/rentabilidad.xlsx` · `/api/ventas/agencias.xlsx` · `/api/cajas/novedades.xlsx` | Exportaciones a Excel |

## Autor

**Jhon Edison Marín León**: auxiliar de sistemas y desarrollador Python (Flask, SQL, Oracle)
en Manizales, Colombia.
[LinkedIn](https://www.linkedin.com/in/jhon-marin-leon) · [GitHub](https://github.com/Jhonmarin07)

Licencia [MIT](LICENSE).
