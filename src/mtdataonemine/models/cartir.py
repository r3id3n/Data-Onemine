from __future__ import annotations
from dataclasses import dataclass

@dataclass
class CartirHeader:
    CartirId: int
    Name: str
    CreatedAt: str
    UpdatedAt: str

