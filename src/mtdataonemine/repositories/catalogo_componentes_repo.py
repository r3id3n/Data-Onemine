# mtdataonemine/repositories/catalogo_componentes_repo.py
"""
Catalogo de componentes (CtrlProdServerV2.Component) con su CP asignada.

Notas sobre la consulta:

  - Nombres de tres partes, igual que en componentes_repo: la aplicacion se
    conecta a MTOnemineServer y sin calificar, Component y [User] se
    buscarian en la base equivocada.

  - CreatedAt es datetimeoffset y pyodbc no sabe leer ese tipo (error
    'ODBC SQL type -155 is not yet supported'). Se convierte a UTC en el
    servidor con SWITCHOFFSET y se entrega como datetime2; la capa de
    servicio la pasa a hora de Chile. Asi las filas guardadas en +00:00 y
    las guardadas en -03:00 / -04:00 quedan en la misma escala.

  - La jerarquia tiene un solo nivel: una CP (CPUBOX) no tiene padre y de
    ella cuelgan RD / UPS / DIO / HAT. Basta un LEFT JOIN al padre directo.
"""
from __future__ import annotations

import logging

import pandas as pd

from mtdataonemine.db import get_engine_local
from mtdataonemine.repositories.componentes_repo import _base

log = logging.getLogger("mtdataonemine.repositories.catalogo_componentes")


def _sql(db: str) -> str:
    return f"""
SELECT
      C.ComponentId
    , C.ParentComponentId
    , NULLIF(LTRIM(RTRIM(P.Code)), '')                                   AS ParentCode
    , NULLIF(LTRIM(RTRIM(C.Code)), '')                                   AS Code
    , NULLIF(LTRIM(RTRIM(C.Name)), '')                                   AS Name
    , NULLIF(LTRIM(RTRIM(C.UnitOfMeasure)), '')                          AS UnitOfMeasure
    , NULLIF(LTRIM(RTRIM(C.[State])), '')                                AS State
    , NULLIF(LTRIM(RTRIM(C.[Description])), '')                          AS Description
    , CONVERT(datetime2, SWITCHOFFSET(C.CreatedAt, '+00:00'))            AS CreatedAtUtc
    , C.CreatedByUser
    , NULLIF(LTRIM(RTRIM(ISNULL(U.FirstName, '') + ' ' + ISNULL(U.LastName, ''))), '')   AS CreatedByName
    , NULLIF(C.UpdatedByUser, 0)                                         AS UpdatedByUser
    , NULLIF(LTRIM(RTRIM(ISNULL(UU.FirstName, '') + ' ' + ISNULL(UU.LastName, ''))), '') AS UpdatedByName
    , CAST(C.isRepairable AS int)                                        AS isRepairable
FROM      [{db}].[dbo].[Component] AS C
LEFT JOIN [{db}].[dbo].[Component] AS P  ON P.ComponentId = C.ParentComponentId
LEFT JOIN [{db}].[dbo].[User]      AS U  ON U.UserId      = C.CreatedByUser
LEFT JOIN [{db}].[dbo].[User]      AS UU ON UU.UserId     = NULLIF(C.UpdatedByUser, 0)
ORDER BY C.ComponentId;
"""


COLUMNAS = [
    "ComponentId", "ParentComponentId", "ParentCode", "Code", "Name",
    "UnitOfMeasure", "State", "Description", "CreatedAtUtc",
    "CreatedByUser", "CreatedByName", "UpdatedByUser", "UpdatedByName",
    "isRepairable",
]


def fetch_catalogo() -> pd.DataFrame:
    """Lee el catalogo completo (son unos cientos de filas)."""
    db = _base("DB_CTRLPROD", "CtrlProdServerV2")
    eng = get_engine_local()
    raw = eng.raw_connection()
    try:
        df = pd.read_sql_query(_sql(db), raw)
    finally:
        try:
            raw.close()
        except Exception:
            pass

    for c in COLUMNAS:
        if c not in df.columns:
            df[c] = pd.NA
    log.debug("Catalogo de componentes: %d filas", len(df))
    return df[COLUMNAS]
