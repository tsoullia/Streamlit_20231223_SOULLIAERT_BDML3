"""Formatage à la française (séparateur de milliers = espace fine, décimale = virgule)."""
from __future__ import annotations

import math

NNBSP = " "


def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def fr_int(x) -> str:
    if not _ok(x):
        return "—"
    return f"{int(round(x)):,}".replace(",", NNBSP)


def fr_dec(x, nd: int = 1) -> str:
    if not _ok(x):
        return "—"
    s = f"{x:,.{nd}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", NNBSP)


def fr_pct(x, nd: int = 1, signed: bool = False) -> str:
    """x est une fraction (0.42 -> « 42,0 % »)."""
    if not _ok(x):
        return "—"
    s = f"{x * 100:+.{nd}f}" if signed else f"{x * 100:.{nd}f}"
    return s.replace(".", ",") + f"{NNBSP}%"


def fr_signed(x, nd: int = 1) -> str:
    if not _ok(x):
        return "—"
    return f"{x:+,.{nd}f}".replace(",", "§").replace(".", ",").replace("§", NNBSP)
