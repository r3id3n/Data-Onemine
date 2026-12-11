# mtdataonemine/ui/components/table.py
from __future__ import annotations
from tkinter import ttk
import pandas as pd


def fill_tree(tree: ttk.Treeview, df: pd.DataFrame | None, columns: list[str] | None = None) -> int:
    """
    Vuelca un DataFrame en un Treeview y devuelve la cantidad de filas.

    Usa itertuples (varias veces mas rapido que iterrows) y tolera que falten
    columnas en el DataFrame, rellenandolas vacias.
    """
    tree.delete(*tree.get_children())
    if df is None or df.empty:
        return 0

    cols = list(columns or tree["columns"])
    presentes = [c for c in cols if c in df.columns]
    for row in df[presentes].itertuples(index=False):
        valores = dict(zip(presentes, row))
        tree.insert("", "end", values=[valores.get(c, "") for c in cols])
    return len(df)
