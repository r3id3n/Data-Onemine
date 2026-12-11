"""
Filtros de texto de la interfaz. componentes_service ya usa regex=False;
los demas no, y un '(' '+' o '[' tecleado por el operador lanza re.error.
"""
import pandas as pd
import pytest

from mtdataonemine.services.estado_service import filtrar_estado
from mtdataonemine.services.operators_service import filtrar_operadores_df


def _estado():
    return pd.DataFrame({"LHD": ["CE001", "CE002"], "Operator": ["Juan (A)", "Ana"]})


def test_filtrar_estado_normal():
    assert len(filtrar_estado(_estado(), "ce001", "")) == 1
    assert len(filtrar_estado(_estado(), "", "ANA")) == 1


@pytest.mark.xfail(strict=True, reason="BUG: filtrar_estado usa regex; '(' lanza re.error")
def test_filtrar_estado_con_parentesis():
    assert len(filtrar_estado(_estado(), "", "juan (")) == 1


def test_filtrar_operadores_normal():
    df = pd.DataFrame({"FirstName": ["Juan", "Ana"], "TagId": [123, 456]})
    assert len(filtrar_operadores_df(df, "456")) == 1


@pytest.mark.xfail(strict=True, reason="BUG: filtrar_operadores_df usa regex; '+' lanza re.error")
def test_filtrar_operadores_con_simbolo():
    df = pd.DataFrame({"FirstName": ["Juan", "Ana"]})
    assert len(filtrar_operadores_df(df, "+")) == 0


def test_loopdata_filter_normal():
    from mtdataonemine.services.loopdata_service import filter_df
    df = pd.DataFrame({"Tag": ["A1", "B2"]})
    assert len(filter_df(df, {"Tag": "a1", "NoExiste": "x"})) == 1


@pytest.mark.xfail(strict=True, reason="BUG: loopdata filter_df usa regex; '[' lanza re.error")
def test_loopdata_filter_con_corchete():
    from mtdataonemine.services.loopdata_service import filter_df
    df = pd.DataFrame({"Tag": ["A[1]", "B2"]})
    assert len(filter_df(df, {"Tag": "a[1"})) == 1
