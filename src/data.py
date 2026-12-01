"""Chargement des données (mis en cache avec st.cache_data)."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from . import config as C


def _ensure_data() -> None:
    """Si les fichiers dérivés manquent, relance le pipeline (nécessite shapely + pyproj + réseau)."""
    needed = [C.CLEAN_CSV, C.REF_CSV, C.GEOJSON, C.QUALITY_JSON]
    if all(p.exists() for p in needed):
        return
    from . import prepare_data

    prepare_data.main()


@st.cache_data(show_spinner="Chargement des radars…")
def load_radars() -> pd.DataFrame:
    _ensure_data()
    df = pd.read_csv(
        C.CLEAN_CSV,
        parse_dates=["date_mise_service"],
        dtype={"code_dep": str, "code_region": str, "id": str},
    )
    df["type"] = pd.Categorical(df["type"], categories=C.TYPE_ORDER, ordered=True)
    df["type_court"] = pd.Categorical(
        df["type_court"], categories=[C.TYPE_SHORT[t] for t in C.TYPE_ORDER], ordered=True
    )
    df["tranche_age"] = pd.Categorical(df["tranche_age"], categories=C.AGE_LABELS, ordered=True)
    df["vma_classe"] = pd.Categorical(df["vma_classe"], categories=C.VMA_CLASSES, ordered=True)
    return df


@st.cache_data(show_spinner=False)
def load_ref() -> pd.DataFrame:
    _ensure_data()
    return pd.read_csv(C.REF_CSV, dtype={"code_dep": str, "code_region": str})


@st.cache_data(show_spinner=False)
def load_geojson() -> dict:
    _ensure_data()
    with open(C.GEOJSON, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_quality() -> dict:
    _ensure_data()
    with open(C.QUALITY_JSON, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_raw_preview(n: int = 8) -> pd.DataFrame:
    """Aperçu du fichier BRUT (avant nettoyage), pour la page Données & qualité."""
    raw = pd.read_csv(C.RAW_CSV, sep=";", encoding="latin-1", dtype=str, nrows=n)
    return raw


@st.cache_data(show_spinner=False)
def geojson_subset(codes: tuple | None) -> dict:
    """Sous-ensemble du GeoJSON (par codes département) ; None = métropole uniquement."""
    gj = load_geojson()
    if codes is None:
        keep = {c for c in load_ref().query("zone == 'Métropole'")["code_dep"]}
    else:
        keep = set(codes)
    return {"type": "FeatureCollection", "features": [f for f in gj["features"] if f["properties"]["code"] in keep]}
