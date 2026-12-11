from datetime import date

import pandas as pd
import pytest

from mtdataonemine.services import zanjas_unique_service as zs

ARGS = ("10.0.0.1", date(2026, 1, 1), "00:00", date(2026, 1, 1), "23:59")


def _raw():
    return pd.DataFrame({
        "TagId": [1, 1, 2],
        "Calle": ["C1", "C1", "C2"],
        "Zanja": ["Z1", "Z1", "Z2"],
        "RSSI": [-50, -60, -70],
        "Timestamp": ["2026-01-01 10:00", "2026-01-01 09:00", "2026-01-01 08:00"],
        "BatteryStatus": ["NUEVA", "VIEJA", "OK"],
    })


def test_dedup_conserva_la_lectura_mas_reciente(monkeypatch):
    monkeypatch.setattr(zs, "fetch_zanjas_unique_raw", lambda *a, **k: _raw())
    out = zs.obtener_zanjas_unique(*ARGS)
    assert len(out) == 2
    assert out.loc[out["TagId"] == 1, "BatteryStatus"].item() == "NUEVA"


@pytest.mark.xfail(strict=True, reason="BUG: sin datos devuelve la columna 'MB' pero con datos "
                                       "devuelve 'Calle' (quedo a medias el cambio MB -> Calle)")
def test_columnas_iguales_con_y_sin_datos(monkeypatch):
    monkeypatch.setattr(zs, "fetch_zanjas_unique_raw", lambda *a, **k: _raw())
    con_datos = list(zs.obtener_zanjas_unique(*ARGS).columns)
    monkeypatch.setattr(zs, "fetch_zanjas_unique_raw", lambda *a, **k: pd.DataFrame())
    sin_datos = list(zs.obtener_zanjas_unique(*ARGS).columns)
    assert con_datos == sin_datos
