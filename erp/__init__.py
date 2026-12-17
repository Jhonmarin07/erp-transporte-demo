"""ERP de transporte — demo de reportes.

Aplicación Flask organizada en Blueprints: cada área del negocio
(ventas, flota, mantenimiento, cajas) vive en su propio módulo.
"""
from flask import Flask, jsonify, request

from . import db
from .config import Config


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    db.init_app(app)

    from .blueprints import cajas, dashboard, flota, mantenimiento, ventas

    for modulo in (dashboard, ventas, flota, mantenimiento, cajas):
        app.register_blueprint(modulo.bp)

    @app.errorhandler(400)
    def solicitud_invalida(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description), 400
        return error

    @app.get("/api/salud")
    def salud():
        return jsonify(estado="ok")

    return app
