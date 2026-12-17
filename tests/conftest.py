from datetime import date

import pytest

from erp import create_app
from erp.seed import generar

FIN_DATOS = date(2026, 6, 30)


@pytest.fixture(scope="session")
def base_de_datos(tmp_path_factory):
    path = tmp_path_factory.mktemp("datos") / "erp_test.db"
    generar(str(path), dias=21, semilla=7, hasta=FIN_DATOS)
    return str(path)


@pytest.fixture()
def app(base_de_datos):
    return create_app({"TESTING": True, "DATABASE": base_de_datos, "AUTO_SEED": False})


@pytest.fixture()
def client(app):
    return app.test_client()
