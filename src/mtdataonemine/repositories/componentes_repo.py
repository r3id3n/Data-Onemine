# mtdataonemine/repositories/componentes_repo.py
"""
Historial de componentes por equipo (CtrlProdServerV2.MachineComponentLog).

Notas sobre la consulta, que explican por que no es la original:

  - Todos los objetos van con nombre de tres partes. La consulta original
    dejaba Component, [Group] y ComponentRevision sin calificar: en SSMS
    funcionan porque la sesion esta posicionada en CtrlProdServerV2, pero la
    aplicacion se conecta a MTOnemineServer y ahi se resolverian contra la
    base equivocada.

  - El filtro por equipo NO va en el WHERE. Ponerlo ahi sobre una columna de
    Machine convierte el LEFT JOIN en INNER (NULL LIKE '...' es desconocido)
    y hace desaparecer las filas "Sin Maquina Asignada". El filtrado por
    equipo/componente se hace en el cliente sobre el resultado.

  - ComponentRevision se elimino: se unia y no se usaba ninguna columna suya.

  - El nombre del equipo NO se resuelve aqui. Se devuelven MachineId y el
    nombre del servidor (que puede venir NULL); la capa de servicio aplica
    encima la lista de equipos manuales. Asi esa lista se edita en un archivo
    sin recompilar, en vez de vivir en un CTE con VALUES dentro del SQL.

  - Los codigos vacios NO son NULL: hay filas en Component con Code = ''
    (los ids bajos, de catalogo antiguo). ISNULL no las atrapa, por eso se
    usa NULLIF(LTRIM(RTRIM(...)), '') y se muestra '#<id>' para poder
    rastrear el componente.
"""
from __future__ import annotations

import logging
import re

import pandas as pd

from mtdataonemine.config.env_loader import get_env
from mtdataonemine.db import get_engine_local

log = logging.getLogger("mtdataonemine.repositories.componentes")

_RE_NOMBRE_BD = re.compile(r"^[A-Za-z0-9_]{1,128}$")


def _base(nombre_var: str, por_defecto: str) -> str:
    """
    Nombre de base de datos desde el .env, validado.

    Se valida aunque no venga del operador: acaba dentro del texto de la
    consulta, y un nombre con caracteres raros seria una via de inyeccion.
    """
    valor = (get_env(nombre_var) or por_defecto).strip()
    if not _RE_NOMBRE_BD.match(valor):
        raise ValueError(
            f"{nombre_var} contiene un nombre de base de datos inválido: {valor!r}"
        )
    return valor


def _sql(db_ctrlprod: str, db_onemine: str, con_inicio: bool, con_fin: bool) -> str:
    condiciones = []
    if con_inicio:
        condiciones.append("M1.CreatedAt >= ?")
    if con_fin:
        # Intervalo semiabierto: el llamador ya sumo el minuto final.
        condiciones.append("M1.CreatedAt <  ?")
    where = ("WHERE " + "\n  AND ".join(condiciones)) if condiciones else ""

    return f"""
SELECT
      M1.MachineComponentLogId                                   AS Id
    , CONVERT(varchar(19), M1.CreatedAt, 120)                    AS Fecha
    , M1.MachineId                                               AS MachineId
    , NULLIF(LTRIM(RTRIM(M2.Name)), '')                          AS EquipoServidor
    , ISNULL(NULLIF(LTRIM(RTRIM(G.Name)), ''), '(sin grupo)')    AS Componente
    , ISNULL(NULLIF(LTRIM(RTRIM(CP.Code)), ''), '')              AS CodComponente
    , CASE
        WHEN M1.ComponentIdInstall IS NOT NULL
         AND M1.ComponentIdRemove  IS NOT NULL THEN 'Reemplazo'
        WHEN M1.ComponentIdInstall IS NOT NULL THEN 'Instalación'
        WHEN M1.ComponentIdRemove  IS NOT NULL THEN 'Retiro'
        ELSE 'Sin movimiento'
      END                                                        AS Movimiento
    , CASE
        WHEN M1.ComponentIdInstall IS NULL THEN 'N/A'
        WHEN NULLIF(LTRIM(RTRIM(C.Code)), '') IS NULL
             THEN CONCAT('#', M1.ComponentIdInstall)
        ELSE C.Code
      END                                                        AS Instalado
    , ISNULL(NULLIF(LTRIM(RTRIM(C.[State])), ''), '-')           AS EstadoInstalado
    , CASE
        WHEN M1.ComponentIdRemove IS NULL THEN 'N/A'
        WHEN NULLIF(LTRIM(RTRIM(CT.Code)), '') IS NULL
             THEN CONCAT('#', M1.ComponentIdRemove)
        ELSE CT.Code
      END                                                        AS Retirado
    , ISNULL(NULLIF(LTRIM(RTRIM(CT.[State])), ''), '-')          AS EstadoRetirado
    , CASE
        WHEN M1.CreatedByUser = 0 THEN 'Sistema'
        WHEN U.UserId IS NULL
             THEN CONCAT('Usuario ', M1.CreatedByUser, ' (no encontrado)')
        ELSE LTRIM(RTRIM(CONCAT(U.FirstName, ' ', U.LastName)))
      END                                                        AS CreadoPor
    , M1.CreatedByUser                                           AS CreadoPorId
    , M1.ComponentId                                             AS ComponentId
    , M1.ComponentIdInstall                                      AS IdInstalado
    , M1.ComponentIdRemove                                       AS IdRetirado
    , M1.ComponentRevisionId                                     AS RevisionId
FROM      [{db_ctrlprod}].[dbo].[MachineComponentLog] AS M1
LEFT JOIN [{db_onemine}].[dbo].[Machine]    AS M2 ON M2.MachineId   = M1.MachineId
LEFT JOIN [{db_ctrlprod}].[dbo].[Component] AS CP ON CP.ComponentId = M1.ComponentId
LEFT JOIN [{db_ctrlprod}].[dbo].[Component] AS C  ON C.ComponentId  = M1.ComponentIdInstall
LEFT JOIN [{db_ctrlprod}].[dbo].[Component] AS CT ON CT.ComponentId = M1.ComponentIdRemove
LEFT JOIN [{db_ctrlprod}].[dbo].[Group]     AS G  ON G.GroupId      = M1.GroupId
LEFT JOIN [{db_ctrlprod}].[dbo].[User]      AS U  ON U.UserId       = M1.CreatedByUser
                                                 AND M1.CreatedByUser <> 0
{where}
ORDER BY M1.CreatedAt DESC;
"""


# Columnas devueltas, en orden. Las que la vista no muestra viajan igual
# porque sirven para la exportacion a Excel.
COLUMNAS = [
    "Id", "Fecha", "MachineId", "EquipoServidor", "Componente", "CodComponente",
    "Movimiento",
    "Instalado", "EstadoInstalado", "Retirado", "EstadoRetirado",
    "CreadoPor", "CreadoPorId", "ComponentId", "IdInstalado", "IdRetirado",
    "RevisionId",
]


def fetch_componentes(inicio_iso: str | None = None,
                      fin_iso: str | None = None) -> pd.DataFrame:
    """
    Lee el historial completo, o el rango indicado.

    inicio_iso / fin_iso: texto con offset ('YYYY-mm-dd HH:MM:SS.ffffff -03:00')
    o None para no acotar ese extremo. El rango es semiabierto: [inicio, fin).
    """
    db_ctrlprod = _base("DB_CTRLPROD", "CtrlProdServerV2")
    db_onemine = _base("DB_ONEMINE", "MTOnemineServer")

    sql = _sql(db_ctrlprod, db_onemine, inicio_iso is not None, fin_iso is not None)
    params = [p for p in (inicio_iso, fin_iso) if p is not None]

    log.debug("Componentes: %s..%s", inicio_iso, fin_iso)

    eng = get_engine_local()
    raw = eng.raw_connection()
    try:
        df = pd.read_sql_query(sql, raw, params=params or None)
    finally:
        try:
            raw.close()
        except Exception:
            pass

    for c in COLUMNAS:
        if c not in df.columns:
            df[c] = pd.NA
    return df[COLUMNAS]
