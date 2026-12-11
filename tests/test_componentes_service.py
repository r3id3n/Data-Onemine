from datetime import date

import pandas as pd
import pytest

from mtdataonemine.services import componentes_service as cs
from mtdataonemine.services import equipos_manuales


def test_build_range_offsets_por_dst():
    ini, fin = cs.build_range(date(2026, 1, 15), date(2026, 7, 15))
    assert ini == "2026-01-15 00:00:00.000000 -03:00"   # verano: -03
    assert fin == "2026-07-16 00:00:00.000000 -04:00"   # invierno: -04, dia siguiente


def test_build_range_extremos_abiertos():
    assert cs.build_range(None, None) == (None, None)


def test_resolver_equipos_prioriza_servidor(monkeypatch):
    monkeypatch.setattr(equipos_manuales, "cargar", lambda: {1: "MANUAL1", 5008: "CE008"})
    df = pd.DataFrame({
        "MachineId": [1, 5008, None, 777],
        "EquipoServidor": ["LHD-SERVIDOR", None, None, "  "],
    })
    out = cs.resolver_equipos(df)
    assert out["Equipo"].tolist() == ["LHD-SERVIDOR", "CE008", cs.SIN_EQUIPO, cs.SIN_EQUIPO]


def test_resolver_equipos_df_vacio_agrega_columna():
    out = cs.resolver_equipos(pd.DataFrame({"MachineId": []}))
    assert "Equipo" in out.columns


def _df():
    return pd.DataFrame({
        "Equipo": ["CE001", "CE002 (taller)"],
        "Componente": ["Motor", "Bomba"],
        "Movimiento": ["Reemplazo", "Retiro"],
        "Instalado": ["A1", "B2"],
        "Retirado": ["X", "Y"],
    })


def test_filtrar_con_caracteres_especiales_no_revienta():
    assert len(cs.filtrar(_df(), equipo="(taller")) == 1
    assert len(cs.filtrar(_df(), componente="*")) == 0


def test_filtrar_combina_con_y():
    assert len(cs.filtrar(_df(), movimiento="Reemplazo", equipo="ce00")) == 1
    assert len(cs.filtrar(_df(), movimiento="Reemplazo", componente="bomba")) == 0


def test_exportar_vacio_falla():
    with pytest.raises(ValueError):
        cs.exportar_excel(pd.DataFrame())
