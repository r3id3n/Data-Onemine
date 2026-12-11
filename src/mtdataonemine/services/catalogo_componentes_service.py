# mtdataonemine/services/catalogo_componentes_service.py
"""
Catalogo de componentes (pestaña Comp. Ctlprod > Compo).

Modelo de datos, tal como esta en CtrlProdServerV2.Component:

  - Una CP (CPUBOX, 'CP-048') es el computador de un equipo. No tiene padre.
    En su Description suele traer un JSON con MODEL y COD-MT; COD-MT es el
    nombre interno del equipo ('MTB-487').
  - De cada CP cuelgan sus componentes (RD, UPS, DIO, HAT): su
    ParentComponentId apunta a la CP. La jerarquia tiene un solo nivel.
  - Lo que no tiene padre y no es CP esta 'en stock' (MTR, ANTY, MBX, o un
    RD/UPS retirado).
  - Las filas sin Code son insumos del catalogo antiguo (fusibles, cables):
    se ocultan por defecto.

Todo se carga una vez (son unos cientos de filas) y se filtra en memoria.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import pandas as pd

from mtdataonemine.repositories.catalogo_componentes_repo import fetch_catalogo

_CL_TZ = "America/Santiago"

TODOS = "Todos"
SIN_ESTADO = "Sin estado"
ASIGNACIONES = (TODOS, "En CP", "En stock")
ESTADOS = (TODOS, "GOOD-AVAILABLE", "GOOD-UNAVAILABLE", "OBSERVATION",
           "BAD", "BAD-REPAIR", SIN_ESTADO)

TIPO_INSUMO = "Insumo"
TIPO_OTRO = "Otro"

# Orden en que se listan los componentes dentro de una CP.
_ORDEN_TIPOS = ("CP", "RD", "UPS", "DIO", "HAT", "MTR", "ANTY", "MBX")

_RE_TIPO = re.compile(r"^([A-Z]+)-")
_RE_NUM = re.compile(r"(\d+)")


# --------------------------------------------------------------- estados ---
def normalizar_estado(valor) -> Optional[str]:
    """
    'GOOD UNAVAILABLE', 'good-unavailable ' -> 'GOOD-UNAVAILABLE'.

    En la base hay al menos una fila con espacio en vez de guion; sin esto
    quedaria fuera del filtro y sin color.
    """
    if valor is None or (isinstance(valor, float) and pd.isna(valor)) or valor is pd.NA:
        return None
    texto = re.sub(r"[\s_]+", "-", str(valor).strip().upper())
    return texto or None


def clasificar_estado(valor) -> str:
    """
    Etiqueta de color para un estado: 'bad', 'ok', 'obs' o ''.

    GOOD-UNAVAILABLE (instalado / en uso) NO es 'ok' aunque contenga la
    palabra AVAILABLE: solo GOOD-AVAILABLE significa disponible en stock.
    """
    n = normalizar_estado(valor)
    if not n:
        return ""
    if n.startswith("BAD"):
        return "bad"
    if n in ("GOOD-AVAILABLE", "AVAILABLE"):
        return "ok"
    if n.startswith("OBSERVATION"):
        return "obs"
    return ""


# ----------------------------------------------------------- utilidades ---
def tipo_de(codigo) -> str:
    """'RD-048' -> 'RD'. Sin codigo -> 'Insumo'."""
    if codigo is None or (isinstance(codigo, float) and pd.isna(codigo)) or codigo is pd.NA:
        return TIPO_INSUMO
    texto = str(codigo).strip().upper()
    if not texto:
        return TIPO_INSUMO
    m = _RE_TIPO.match(texto)
    return m.group(1) if m else TIPO_OTRO


def _es_marcador(valor: str) -> bool:
    """'MTB-xxx' / 'MTB-XXX' es un relleno, no un equipo."""
    return "XXX" in valor.upper()


def leer_descripcion(texto) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Separa la Description en (modelo, cod_mt, nota).

    Si es un JSON se extraen MODEL y COD-MT; si es texto libre
    ('Instalado en LE024') se devuelve como nota.
    """
    if texto is None or (isinstance(texto, float) and pd.isna(texto)) or texto is pd.NA:
        return None, None, None
    s = str(texto).strip()
    if not s:
        return None, None, None
    if s.startswith("{"):
        try:
            datos = json.loads(s)
        except ValueError:
            return None, None, s
        if isinstance(datos, dict):
            modelo = str(datos.get("MODEL") or "").strip() or None
            cod = str(datos.get("COD-MT") or "").strip() or None
            if cod and _es_marcador(cod):
                cod = None
            return modelo, cod, None
    return None, None, s


def _clave_natural(codigo: str):
    """'CP-9' antes que 'CP-10'."""
    texto = str(codigo or "")
    m = _RE_NUM.search(texto)
    return (texto[: m.start()] if m else texto, int(m.group(1)) if m else -1, texto)


def _orden_tipo(tipo: str) -> int:
    return _ORDEN_TIPOS.index(tipo) if tipo in _ORDEN_TIPOS else len(_ORDEN_TIPOS)


def _nombre_usuario(user_id, nombre) -> str:
    if nombre is not None and not (isinstance(nombre, float) and pd.isna(nombre)) \
            and nombre is not pd.NA and str(nombre).strip():
        return str(nombre).strip()
    if user_id is None or pd.isna(user_id):
        return ""
    if int(user_id) == 0:
        return "Sistema"
    return f"Usuario {int(user_id)}"


def _texto(v) -> Optional[str]:
    if v is None or v is pd.NA or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    return s or None


# ------------------------------------------------------------ preparacion ---
COLUMNAS = [
    "ComponentId", "ParentComponentId", "Codigo", "Nombre", "Tipo", "UM",
    "Estado", "EstadoOriginal", "Modelo", "CodMT", "Nota", "Reparable",
    "Creado", "CreadoPor", "ModificadoPor",
    "EsInsumo", "EsCP", "CP", "CodMTEquipo",
]


def preparar(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte las filas de la base en las columnas que usa la pestaña."""
    if df is None or df.empty:
        return pd.DataFrame(columns=COLUMNAS)

    out = pd.DataFrame()
    out["ComponentId"] = pd.to_numeric(df["ComponentId"], errors="coerce").astype("Int64")
    out["ParentComponentId"] = pd.to_numeric(df["ParentComponentId"], errors="coerce").astype("Int64")

    codigos = df["Code"].map(_texto)
    out["EsInsumo"] = codigos.isna()
    out["Codigo"] = [
        c if c else f"#{i}" for c, i in zip(codigos, out["ComponentId"])
    ]
    out["Nombre"] = df["Name"].map(_texto).fillna("")
    out["Tipo"] = codigos.map(tipo_de)
    out["UM"] = df["UnitOfMeasure"].map(_texto).fillna("")

    out["EstadoOriginal"] = df["State"].map(_texto)
    out["Estado"] = df["State"].map(normalizar_estado)

    partes = df["Description"].map(leer_descripcion)
    out["Modelo"] = [p[0] for p in partes]
    out["CodMT"] = [p[1] for p in partes]
    out["Nota"] = [p[2] for p in partes]

    out["Reparable"] = pd.to_numeric(df["isRepairable"], errors="coerce") \
        .map(lambda v: "Sí" if v == 1 else ("No" if v == 0 else ""))

    fechas = pd.to_datetime(df["CreatedAtUtc"], errors="coerce")
    if fechas.dt.tz is None:
        fechas = fechas.dt.tz_localize("UTC")
    out["Creado"] = fechas.dt.tz_convert(_CL_TZ).dt.strftime("%Y-%m-%d %H:%M").fillna("")

    out["CreadoPor"] = [
        _nombre_usuario(u, n) for u, n in zip(df["CreatedByUser"], df["CreatedByName"])
    ]
    out["ModificadoPor"] = [
        _nombre_usuario(u, n) if not pd.isna(u) else ""
        for u, n in zip(df["UpdatedByUser"], df["UpdatedByName"])
    ]

    # Una fila es CP si su codigo lo dice o si algun componente cuelga de ella.
    padres = set(out["ParentComponentId"].dropna().astype(int))
    out["EsCP"] = (out["Tipo"] == "CP") | out["ComponentId"].map(
        lambda i: pd.notna(i) and int(i) in padres)

    codigo_por_id = dict(zip(out["ComponentId"], out["Codigo"]))
    padre_cod = df["ParentCode"].map(_texto)

    def _cp(fila_es_cp, codigo, parent_id, parent_code):
        if pd.notna(parent_id):
            return parent_code or codigo_por_id.get(parent_id) or f"#{int(parent_id)}"
        return codigo if fila_es_cp else None

    out["CP"] = [
        _cp(e, c, p, pc)
        for e, c, p, pc in zip(out["EsCP"], out["Codigo"], out["ParentComponentId"], padre_cod)
    ]

    # COD-MT del equipo al que pertenece cada fila (el de su CP), para que
    # buscar 'MTB-487' traiga la CP y todos sus componentes.
    codmt_cp = {
        c: m for c, m, es in zip(out["Codigo"], out["CodMT"], out["EsCP"]) if es and m
    }
    out["CodMTEquipo"] = out["CP"].map(lambda c: codmt_cp.get(c) if c else None)

    return out[COLUMNAS].reset_index(drop=True)


def obtener_catalogo() -> pd.DataFrame:
    """Lee y prepara el catalogo. Pensado para llamarse en un hilo aparte."""
    return preparar(fetch_catalogo())


def tipos_disponibles(df: pd.DataFrame, incluir_insumos: bool = False) -> list[str]:
    """Valores para el selector de tipo, en el orden habitual."""
    if df is None or df.empty:
        return [TODOS]
    tipos = set(df["Tipo"].dropna())
    if not incluir_insumos:
        tipos.discard(TIPO_INSUMO)
    return [TODOS] + sorted(tipos, key=lambda t: (_orden_tipo(t), t))


# --------------------------------------------------------------- filtros ---
def _contiene(serie: pd.Series, texto: str) -> pd.Series:
    """Coincidencia parcial sin mayusculas; regex=False para que '(' no rompa."""
    return serie.fillna("").astype(str).str.contains(
        texto.strip(), case=False, na=False, regex=False)


def filtrar(
    df: pd.DataFrame,
    *,
    equipo: str = "",
    componente: str = "",
    tipo: str = TODOS,
    asignacion: str = TODOS,
    estado: str = TODOS,
    incluir_insumos: bool = False,
) -> pd.DataFrame:
    """
    Filas que cumplen todos los filtros (se combinan con Y).

    equipo     : codigo de la CP o su COD-MT ('CP-048', 'MTB-487').
                 Trae la CP y todo lo que cuelga de ella.
    componente : codigo o nombre del componente ('RD-048', 'monitor').
    """
    if df is None or df.empty:
        return df

    out = df
    if not incluir_insumos:
        out = out[~out["EsInsumo"]]
    if equipo.strip():
        out = out[_contiene(out["CP"], equipo) | _contiene(out["CodMTEquipo"], equipo)]
    if componente.strip():
        out = out[_contiene(out["Codigo"], componente) | _contiene(out["Nombre"], componente)]
    if tipo and tipo != TODOS:
        out = out[out["Tipo"] == tipo]
    if asignacion == "En CP":
        out = out[out["CP"].notna()]
    elif asignacion == "En stock":
        out = out[out["CP"].isna()]
    if estado == SIN_ESTADO:
        out = out[out["Estado"].isna()]
    elif estado and estado != TODOS:
        out = out[out["Estado"] == estado]
    return out


# -------------------------------------------------------------- agrupado ---
@dataclass
class Grupo:
    """Una CP con los componentes suyos que pasaron el filtro."""
    cp: str
    fila: Optional[dict]          # la fila de la CP (None si no existe)
    cp_coincide: bool             # la CP misma paso el filtro
    hijos: list = field(default_factory=list)


def _ordenar(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    clave = [(_orden_tipo(t), _clave_natural(c)) for t, c in zip(df["Tipo"], df["Codigo"])]
    orden = sorted(range(len(df)), key=lambda i: clave[i])
    return df.iloc[orden]


def agrupar(filtrado: pd.DataFrame, completo: pd.DataFrame) -> tuple[list[Grupo], pd.DataFrame]:
    """
    Arma la vista por CP.

    Devuelve (grupos, stock). Si un componente pasa el filtro pero su CP no
    (p. ej. se busco 'RD-048'), la CP igual aparece como encabezado, para
    ver a que equipo pertenece; cp_coincide queda en False.
    """
    if filtrado is None or filtrado.empty:
        return [], pd.DataFrame(columns=COLUMNAS)

    filas_cp = {}
    if completo is not None and not completo.empty:
        for fila in completo[completo["EsCP"]].to_dict("records"):
            filas_cp.setdefault(fila["Codigo"], fila)

    con_cp = filtrado[filtrado["CP"].notna()]
    grupos: list[Grupo] = []
    for cp in sorted(con_cp["CP"].unique(), key=_clave_natural):
        del_grupo = con_cp[con_cp["CP"] == cp]
        es_cabecera = del_grupo["EsCP"] & (del_grupo["Codigo"] == cp)
        hijos = _ordenar(del_grupo[~es_cabecera])
        grupos.append(Grupo(
            cp=cp,
            fila=filas_cp.get(cp),
            cp_coincide=bool(es_cabecera.any()),
            hijos=hijos.to_dict("records"),
        ))

    stock = _ordenar(filtrado[filtrado["CP"].isna()])
    return grupos, stock


def resumen(grupos: list[Grupo], stock: pd.DataFrame, total: int) -> str:
    componentes = sum(len(g.hijos) for g in grupos)
    n_stock = 0 if stock is None else len(stock)
    return (f"{len(grupos)} CP · {componentes} componentes en CP · "
            f"{n_stock} en stock — de {total} registros")


# ------------------------------------------------------------ exportacion ---
_COLUMNAS_EXCEL = {
    "CP": "CP", "CodMTEquipo": "Equipo (COD-MT)", "Codigo": "Código",
    "Nombre": "Nombre", "Tipo": "Tipo", "UM": "UM", "Estado": "Estado",
    "EstadoOriginal": "Estado (original)", "Modelo": "Modelo", "CodMT": "COD-MT",
    "Nota": "Nota", "Reparable": "Reparable", "Creado": "Creado",
    "CreadoPor": "Creado por", "ModificadoPor": "Modificado por",
    "ComponentId": "ComponentId", "ParentComponentId": "ParentComponentId",
}


def exportar_excel(df: pd.DataFrame, destino: Optional[str] = None) -> str:
    """Exporta lo filtrado como tabla plana, una fila por componente."""
    if df is None or df.empty:
        raise ValueError("No hay datos para exportar.")
    if destino is None:
        base = os.path.expanduser("~/Desktop")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = os.path.join(base, f"Catalogo_componentes_{ts}.xlsx")
    tabla = df[list(_COLUMNAS_EXCEL)].rename(columns=_COLUMNAS_EXCEL)
    tabla.to_excel(destino, index=False)
    return destino
