"""
Catalogo de componentes (Comp. Ctlprod > Compo).

Las filas de prueba son reales, tomadas de CtrlProdServerV2.Component, en el
formato que entrega catalogo_componentes_repo (CreatedAtUtc ya en UTC).
"""
from datetime import datetime

import pandas as pd
import pytest

from mtdataonemine.services import catalogo_componentes_service as cat

_JSON_CP094 = '{"MODEL":"CPUBOX-DUMPER","COD-MT":"MTB-487"}'
_JSON_CP099 = '{"MODEL":"CPUBOX-DUMPER","COD-MT":"MTB-xxx"}'

# (id, padre, parent_code, code, name, um, state, description, utc, creador, upd, upd_name, reparable)
_FILAS = [
    (7, None, None, None, "Fusible 1 ATO (A)", "UNIDAD", None, None,
     datetime(2025, 4, 1, 17, 18), 1, None, None, 0),
    (1014, None, None, "CP-048", "CPUBOX CP-048", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 8, 13, 20, 56), 1, None, None, 1),
    (1016, 1014, "CP-048", "RD-048", "READER RD-048", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 8, 13, 20, 57), 1, None, None, 1),
    (1017, 1014, "CP-048", "DIO-048", "OCTOACOPLADOR DIO-048", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 8, 13, 20, 57), 1, None, None, 1),
    (1054, 1014, "CP-048", "UPS-081", "UPS INTERNA UPS-081", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 11, 3, 16, 2), 1, 28, "Ricardo Calahuana Muñoz", 1),
    (1126, None, None, "CP-094", "CPUBOX CP-094", "UNIDAD", "GOOD-UNAVAILABLE", _JSON_CP094,
     datetime(2026, 3, 4, 19, 23), 1, 1085, "Gabriel Cortes", 1),
    (1140, 1126, "CP-094", "RD-087", "READER RD-087", "UNIDAD", "GOOD-AVAILABLE", '{"MODEL":"RD-DUMPER"}',
     datetime(2026, 3, 4, 19, 25), 1, 28, "Ricardo Calahuana Muñoz", 1),
    (1131, None, None, "CP-099", "CPUBOX CP-099", "UNIDAD", "GOOD-UNAVAILABLE", _JSON_CP099,
     datetime(2026, 3, 4, 19, 23), 1, None, None, 1),
    (60, None, None, "CP-012", "CPUBOX CP-012", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 6, 12, 18, 4), 1, None, None, 1),
    (1005, 66, "CP-018", "DIO-047", "OCTOACOPLADOR DIO-047", "UNIDAD", "GOOD UNAVAILABLE", None,
     datetime(2025, 8, 13, 19, 24), 1, 28, "Ricardo Calahuana Muñoz", 1),
    (1328, None, None, "MTR-116", "MONITOR MTR-116", "UNIDAD", "GOOD-AVAILABLE", None,
     datetime(2026, 11, 18, 20, 52), 0, None, None, 1),
    (1293, None, None, "MTR-059", "MONITOR MTR-059", "UNIDAD", "GOOD-UNAVAILABLE", "Instalado en LE024",
     datetime(2026, 10, 5, 9, 24), 4, None, None, 1),
    (1007, None, None, "UPS-061", "UPS INTERNA UPS-061", "UNIDAD", "BAD-REPAIR", None,
     datetime(2025, 8, 13, 19, 26), 1, 28, "Ricardo Calahuana Muñoz", 1),
    # Guardada en +00:00: 2025-11-26 17:29 UTC son las 14:29 en Chile (-03).
    (1061, None, None, "CP-082", "CPUBOX CP-082", "UNIDAD", "GOOD-UNAVAILABLE", None,
     datetime(2025, 11, 26, 17, 29), 27, None, None, 1),
]
_NOMBRES = {1: "Víctor Alcayaga", 4: "Felipe Valencia", 27: "Nicolas Rojas Gonzalez"}


def _crudo() -> pd.DataFrame:
    cols = ["ComponentId", "ParentComponentId", "ParentCode", "Code", "Name",
            "UnitOfMeasure", "State", "Description", "CreatedAtUtc",
            "CreatedByUser", "UpdatedByUser", "UpdatedByName", "isRepairable"]
    df = pd.DataFrame(_FILAS, columns=cols)
    df["CreatedByName"] = df["CreatedByUser"].map(_NOMBRES)
    return df


@pytest.fixture
def cat_df():
    return cat.preparar(_crudo())


def _fila(df, codigo):
    return df[df["Codigo"] == codigo].iloc[0]


# ---------------------------------------------------------------- estados ---
@pytest.mark.parametrize("valor, esperado", [
    ("GOOD UNAVAILABLE", "GOOD-UNAVAILABLE"),
    (" good-available ", "GOOD-AVAILABLE"),
    ("", None),
    (None, None),
])
def test_normalizar_estado(valor, esperado):
    assert cat.normalizar_estado(valor) == esperado


@pytest.mark.parametrize("valor, esperado", [
    ("BAD", "bad"),
    ("BAD-REPAIR", "bad"),
    ("GOOD-AVAILABLE", "ok"),
    ("GOOD-UNAVAILABLE", ""),     # en uso: NO es verde aunque diga AVAILABLE
    ("GOOD UNAVAILABLE", ""),
    ("OBSERVATION", "obs"),
    (None, ""),
])
def test_clasificar_estado(valor, esperado):
    assert cat.clasificar_estado(valor) == esperado


# ------------------------------------------------------------ descripcion ---
def test_descripcion_json():
    assert cat.leer_descripcion(_JSON_CP094) == ("CPUBOX-DUMPER", "MTB-487", None)


def test_descripcion_cod_mt_de_relleno_se_descarta():
    assert cat.leer_descripcion(_JSON_CP099) == ("CPUBOX-DUMPER", None, None)


def test_descripcion_texto_libre_es_nota():
    assert cat.leer_descripcion("Instalado en LE024") == (None, None, "Instalado en LE024")


def test_descripcion_json_roto_es_nota():
    assert cat.leer_descripcion('{"MODEL":') == (None, None, '{"MODEL":')


# ------------------------------------------------------------- preparar ---
def test_cp_y_sus_componentes(cat_df):
    assert bool(_fila(cat_df, "CP-048")["EsCP"])
    assert _fila(cat_df, "CP-048")["CP"] == "CP-048"
    assert _fila(cat_df, "RD-048")["CP"] == "CP-048"
    assert not bool(_fila(cat_df, "RD-048")["EsCP"])


def test_stock_no_tiene_cp(cat_df):
    assert pd.isna(_fila(cat_df, "MTR-116")["CP"])
    assert pd.isna(_fila(cat_df, "UPS-061")["CP"])


def test_cp_sin_componentes_sigue_siendo_cp(cat_df):
    """CP-012 no tiene hijos en esta muestra: es CP por su codigo."""
    assert bool(_fila(cat_df, "CP-012")["EsCP"])
    assert _fila(cat_df, "CP-012")["CP"] == "CP-012"


def test_padre_fuera_de_la_muestra_usa_parent_code(cat_df):
    assert _fila(cat_df, "DIO-047")["CP"] == "CP-018"


def test_insumo_sin_codigo(cat_df):
    f = _fila(cat_df, "#7")
    assert bool(f["EsInsumo"]) and f["Tipo"] == cat.TIPO_INSUMO


def test_estado_normalizado_y_original(cat_df):
    f = _fila(cat_df, "DIO-047")
    assert f["Estado"] == "GOOD-UNAVAILABLE"
    assert f["EstadoOriginal"] == "GOOD UNAVAILABLE"


def test_cod_mt_se_hereda_a_los_componentes(cat_df):
    assert _fila(cat_df, "CP-094")["CodMT"] == "MTB-487"
    assert pd.isna(_fila(cat_df, "RD-087")["CodMT"])
    assert _fila(cat_df, "RD-087")["CodMTEquipo"] == "MTB-487"


def test_fechas_en_hora_de_chile(cat_df):
    assert _fila(cat_df, "CP-082")["Creado"] == "2025-11-26 14:29"     # verano, -03
    assert _fila(cat_df, "CP-048")["Creado"] == "2025-08-13 16:56"     # invierno, -04


def test_usuarios(cat_df):
    assert _fila(cat_df, "MTR-116")["CreadoPor"] == "Sistema"
    assert _fila(cat_df, "CP-094")["ModificadoPor"] == "Gabriel Cortes"
    assert _fila(cat_df, "CP-048")["ModificadoPor"] == ""


def test_preparar_vacio():
    out = cat.preparar(pd.DataFrame())
    assert out.empty and list(out.columns) == cat.COLUMNAS


# --------------------------------------------------------------- filtros ---
def _codigos(df):
    return sorted(df["Codigo"])


def test_filtro_equipo_trae_cp_y_componentes(cat_df):
    out = cat.filtrar(cat_df, equipo="cp-048")
    assert _codigos(out) == ["CP-048", "DIO-048", "RD-048", "UPS-081"]


def test_filtro_equipo_por_cod_mt(cat_df):
    out = cat.filtrar(cat_df, equipo="MTB-487")
    assert _codigos(out) == ["CP-094", "RD-087"]


def test_filtro_componente_por_codigo_o_nombre(cat_df):
    assert _codigos(cat.filtrar(cat_df, componente="RD-048")) == ["RD-048"]
    assert _codigos(cat.filtrar(cat_df, componente="monitor")) == ["MTR-059", "MTR-116"]


def test_filtro_con_simbolos_no_falla(cat_df):
    assert cat.filtrar(cat_df, componente="(").empty
    assert cat.filtrar(cat_df, equipo="[+").empty


def test_filtro_insumos_ocultos_por_defecto(cat_df):
    assert "#7" not in set(cat.filtrar(cat_df)["Codigo"])
    assert "#7" in set(cat.filtrar(cat_df, incluir_insumos=True)["Codigo"])


def test_filtro_asignacion(cat_df):
    en_stock = cat.filtrar(cat_df, asignacion="En stock")
    assert _codigos(en_stock) == ["MTR-059", "MTR-116", "UPS-061"]
    assert cat.filtrar(cat_df, asignacion="En CP")["CP"].notna().all()


def test_filtro_estado_incluye_variante_con_espacio(cat_df):
    out = cat.filtrar(cat_df, estado="GOOD-UNAVAILABLE", tipo="DIO")
    assert _codigos(out) == ["DIO-047", "DIO-048"]


def test_filtro_tipo(cat_df):
    assert _codigos(cat.filtrar(cat_df, tipo="UPS")) == ["UPS-061", "UPS-081"]


def test_tipos_disponibles_en_orden(cat_df):
    assert cat.tipos_disponibles(cat_df) == ["Todos", "CP", "RD", "UPS", "DIO", "MTR"]
    assert cat.TIPO_INSUMO in cat.tipos_disponibles(cat_df, incluir_insumos=True)


# -------------------------------------------------------------- agrupado ---
def test_agrupar_por_cp(cat_df):
    grupos, stock = cat.agrupar(cat.filtrar(cat_df, equipo="CP-048"), cat_df)
    assert len(grupos) == 1 and stock.empty
    g = grupos[0]
    assert g.cp == "CP-048" and g.cp_coincide
    # Dentro de la CP: RD, UPS, DIO (orden habitual de tipos).
    assert [h["Codigo"] for h in g.hijos] == ["RD-048", "UPS-081", "DIO-048"]


def test_agrupar_busqueda_de_componente_muestra_su_cp(cat_df):
    grupos, _ = cat.agrupar(cat.filtrar(cat_df, componente="RD-087"), cat_df)
    assert grupos[0].cp == "CP-094"
    assert not grupos[0].cp_coincide              # CP solo como contexto
    assert grupos[0].fila["Codigo"] == "CP-094"   # pero con sus datos


def test_agrupar_orden_natural_de_cp(cat_df):
    grupos, _ = cat.agrupar(cat.filtrar(cat_df, tipo="CP"), cat_df)
    assert [g.cp for g in grupos] == ["CP-012", "CP-048", "CP-082", "CP-094", "CP-099"]


def test_agrupar_stock(cat_df):
    grupos, stock = cat.agrupar(cat.filtrar(cat_df, asignacion="En stock"), cat_df)
    assert grupos == []
    assert list(stock["Codigo"]) == ["UPS-061", "MTR-059", "MTR-116"]


def test_agrupar_padre_ausente_no_falla(cat_df):
    grupos, _ = cat.agrupar(cat.filtrar(cat_df, componente="DIO-047"), cat_df)
    assert grupos[0].cp == "CP-018" and grupos[0].fila is None


def test_resumen(cat_df):
    grupos, stock = cat.agrupar(cat.filtrar(cat_df), cat_df)
    assert cat.resumen(grupos, stock, len(cat_df)) == \
        "6 CP · 5 componentes en CP · 3 en stock — de 14 registros"


# ------------------------------------------------------------ exportacion ---
def test_exportar_excel(cat_df, tmp_path):
    destino = cat.exportar_excel(cat.filtrar(cat_df, equipo="CP-048"), str(tmp_path / "x.xlsx"))
    hoja = pd.read_excel(destino)
    assert len(hoja) == 4
    assert {"CP", "Equipo (COD-MT)", "Código", "Estado"} <= set(hoja.columns)


def test_exportar_vacio(cat_df):
    with pytest.raises(ValueError):
        cat.exportar_excel(cat_df.iloc[0:0])
