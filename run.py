"""Punto de entrada.

    python run.py            -> servidor de producción con Waitress (http://127.0.0.1:5000)
    python run.py --debug    -> servidor de desarrollo de Flask con recarga automática
"""
import os
import sys

from erp import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    if "--debug" in sys.argv:
        app.run(host=host, port=port, debug=True)
    else:
        from waitress import serve

        print(f"ERP Transporte (demo) en http://{host}:{port}")
        serve(app, host=host, port=port, threads=8)
