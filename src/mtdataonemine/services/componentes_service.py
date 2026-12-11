# mtdataonemine/services/componentes_service.py
"""
Historial de componentes: rango de fechas, filtros y exportacion.

Sobre el rango: MachineComponentLog.CreatedAt es datetimeoffset, asi que el
offset se calcula con zoneinfo segun la fecha (-03:00 o -04:00) y NUNCA se
escribe a mano. El intervalo es SEMIABIERTO, [inicio, fin): al limite final
se le suma un minuto, de modo que 'hasta las 23:59' incluya de verdad todo
ese minuto y, en el dia en que el reloj atrasa, tambien la hora repetida.
"""
from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta
from typing import Optional, Tuple
from zoneinfo import ZoneInfo

import pandas as pd

from mtdataonemine.repositories.componentes_repo import fetch_componentes
from mtdataonemine.services import equipos_manuales

_CL_TZ = ZoneInfo("America/Santiago")

MOVIMIENTOS = ("Todos", "Reemplazo", "Instalación", "Retiro", "Sin movimiento")

# Columnas que se muestran en la tabla, en orden.
# ComponentId / su código no se muestran: son casi siempre nulos y no
# aportan al operador. Siguen viajando hasta la exportación a Excel.
COLUMNAS_VISIBLES = [
    "Fecha", "Equipo", "Componente", "Movimiento",
    "Instalado", "EstadoInstalado", "Retirado", "EstadoRetirado", "CreadoPor",
]

ENCABEZADOS = {
    "Fecha": "Fecha",
    "Equipo": "Equipo",
    "Componente": "Componente",
    "Movimiento": "Movimiento",
    "Instalado": "Instalado",
    "EstadoInstalado": "Est. Inst.",
    "Retirado": "Retirado",
    "EstadoRetirado": "Est. Ret.",
    "CreadoPor": "Creado por",
}


def _fmt_sql_dtoffset(dt: datetime) -> str:
    """'YYYY-mm-dd HH:MM:SS.ffffff ±HH:MM' en hora de Chile, con DST correcto."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_CL_TZ)
    local = dt.astimezone(_CL_TZ)
    off = local.strftime("%z")
    off = off[:3] + ":" + off[3:]
    return local.strftime(f"%Y-%m-%d %H:%M:%S.%f {off}")


def build_range(inicio: date | None, fin: date | None) -> Tuple[Optional[str], Optional[str]]:
    """
    Convierte dos fechas en los limites del filtro.

    Cualquiera puede ser None (extremo sin acotar). El final abarca el dia
    completo: se toma el dia siguiente a las 00:00 como limite exclusivo.
    """
    ini_iso = None
    fin_iso = None
    if inicio is not None:
        ini_iso = _fmt_sql_dtoffset(datetime.combine(inicio, time(0, 0), tzinfo=_CL_TZ))
    if fin is not None:
        limite = datetime.combine(fin, time(0, 0), tzinfo=_CL_TZ) + timedelta(days=1)
        fin_iso = _fmt_sql_dtoffset(limite)
    return ini_iso, fin_iso


SIN_EQUIPO = "Sin Máquina Asignada"


def resolver_equipos(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula la columna 'Equipo' combinando tres fuentes, en este orden:

        1. el nombre que devuelve MTOnemineServer.Machine
        2. la lista de equipos manuales (archivo editable)
        3. 'Sin Máquina Asignada'

    El orden importa: la lista manual es un RESPALDO. Los MachineId 1..7
    existen en ambos lados y designan equipos distintos, asi que un nombre
    del servidor nunca debe ser sustituido por el manual.
    """
    if df is None or df.empty:
        if df is not None and "Equipo" not in df.columns:
            df = df.assign(Equipo=pd.Series(dtype="object"))
        return df

    mapa = equipos_manuales.cargar()

    # Int64 (entero que admite nulos): con el tipo por defecto, un MachineId
    # NULL convierte la columna a float y '5008.0' no coincide con la clave.
    ids = pd.to_numeric(df["MachineId"], errors="coerce").astype("Int64")
    manual = ids.map(lambda v: mapa.get(int(v)) if pd.notna(v) else None)

    servidor = df["EquipoServidor"].astype("object").where(
        df["EquipoServidor"].notna() & (df["EquipoServidor"].astype(str).str.strip() != ""),
        other=None,
    )

    out = df.copy()
    out["Equipo"] = servidor.combine_first(manual).fillna(SIN_EQUIPO)
    out["MachineId"] = ids
    return out


def obtener_componentes(inicio: date | None = None,
                        fin: date | None = None) -> pd.DataFrame:
    """
    Historial de componentes. Sin fechas devuelve todo (son ~3.400 filas).

    Pensado para llamarse desde un hilo secundario.
    """
    ini_iso, fin_iso = build_range(inicio, fin)
    df = fetch_componentes(ini_iso, fin_iso)
    if df is None:
        return pd.DataFrame()
    return resolver_equipos(df)


def _contiene(serie: pd.Series, texto: str) -> pd.Series:
    """
    Coincidencia parcial sin distinguir mayusculas.

    regex=False es deliberado: sin el, un parentesis o un asterisco escrito
    por el operador hace que pandas lance re.error.
    """
    return serie.astype(str).str.contains(texto.strip(), case=False, na=False, regex=False)


def filtrar(
    df: pd.DataFrame,
    *,
    equipo: str = "",
    componente: str = "",
    instalado: str = "",
    retirado: str = "",
    movimiento: str = "Todos",
) -> pd.DataFrame:
    """
    Aplica los filtros en memoria. Todos son opcionales y se combinan con Y.

    Son los cuatro de la interfaz original (Equipo, Componente, Instalado,
    Retirado) mas el selector de tipo de movimiento.
    """
    if df is None or df.empty:
        return df

    out = df
    if movimiento and movimiento != "Todos":
        out = out[out["Movimiento"] == movimiento]
    if equipo.strip():
        out = out[_contiene(out["Equipo"], equipo)]
    if componente.strip():
        out = out[_contiene(out["Componente"], componente)]
    if instalado.strip():
        out = out[_contiene(out["Instalado"], instalado)]
    if retirado.strip():
        out = out[_contiene(out["Retirado"], retirado)]
    return out


def exportar_excel(df: pd.DataFrame, destino: Optional[str] = None) -> str:
    """Exporta el detalle completo, incluidas las columnas ocultas en pantalla."""
    if df is None or df.empty:
        raise ValueError("No hay datos para exportar.")
    if destino is None:
        base = os.path.expanduser("~/Desktop")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = os.path.join(base, f"Componentes_{ts}.xlsx")
    df.to_excel(destino, index=False)
    return destino
