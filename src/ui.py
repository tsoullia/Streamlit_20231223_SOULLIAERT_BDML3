"""Composants d'interface partagés : filtres globaux (sidebar), périmètre, en-têtes, CSS.

Logique de filtrage (importante pour comprendre les KPIs)
---------------------------------------------------------
  * Filtres « TRANCHE DU PARC » : période de mise en service, type de radar, classe de VMA.
    Ils s'appliquent AUSSI au benchmark national (on compare des choses comparables).
  * Filtres « TERRITOIRE » : zone, région, département. Ils définissent le périmètre étudié ;
    le benchmark reste la France entière (mêmes radars de la tranche choisie).
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from . import config as C
from . import kpis

ALL_ZONES = ["France entière", "Métropole", "Outre-mer"]


# ------------------------------------------------------------------ objets
@dataclass(frozen=True)
class Filters:
    years: tuple
    types: tuple
    vma: tuple
    zone: str
    regions: tuple
    deps: tuple


@dataclass
class Scope:
    f: Filters
    df_slice: pd.DataFrame        # France entière, tranche du parc filtrée (= benchmark)
    df_scope: pd.DataFrame        # périmètre territorial + tranche du parc
    df_scope_all_years: pd.DataFrame  # idem mais sans filtre de période (pour les évolutions N vs N-1)
    ref_scope: pd.DataFrame       # départements du périmètre
    stats_nat: pd.DataFrame       # statistiques par département (France entière, tranche du parc)
    stats_scope: pd.DataFrame     # statistiques par département du périmètre
    nat: dict                     # KPIs France entière (benchmark)
    loc: dict                     # KPIs du périmètre
    label: str                    # description lisible du périmètre


# ------------------------------------------------------------------ caches
@st.cache_data(show_spinner=False)
def cached_dept_stats(df: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    return kpis.dept_stats(df, ref)


# ------------------------------------------------------------------ sidebar
def _defaults(df: pd.DataFrame) -> dict:
    return {
        "f_years": (int(df["annee"].min()), int(df["annee"].max())),
        "f_types": list(C.TYPE_ORDER),
        "f_vma": list(C.VMA_CLASSES),
        "f_zone": "France entière",
        "f_regions": [],
        "f_deps": [],
    }


def _reset_filters(defaults: dict) -> None:
    for k, v in defaults.items():
        st.session_state[k] = v


def render_sidebar(df: pd.DataFrame, ref: pd.DataFrame) -> Filters:
    """Dessine les filtres globaux et retourne leur état (6 contrôles + réinitialisation)."""
    defaults = _defaults(df)
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)

    with st.sidebar:
        st.markdown("### Filtres")
        st.caption("Ils s'appliquent à toutes les pages.")

        st.markdown("**Tranche du parc**")
        st.slider(
            "Année de mise en service",
            min_value=defaults["f_years"][0],
            max_value=defaults["f_years"][1],
            key="f_years",
            help="Filtre sur l'année de mise en service du radar actuellement en place.",
        )
        st.multiselect(
            "Type de radar",
            options=C.TYPE_ORDER,
            format_func=lambda t: C.TYPE_LABELS[t],
            key="f_types",
        )
        st.multiselect("Classe de VMA", options=C.VMA_CLASSES, key="f_vma",
                       help="VMA = vitesse maximale autorisée au point de contrôle.")

        st.markdown("**Territoire**")
        st.radio("Zone", ALL_ZONES, key="f_zone", horizontal=True)
        zone = st.session_state["f_zone"]
        ref_z = ref if zone == "France entière" else ref[ref["zone"] == zone]
        regions = sorted(ref_z["nom_region"].dropna().unique())
        st.session_state["f_regions"] = [r for r in st.session_state["f_regions"] if r in regions]
        st.multiselect("Région", options=regions, key="f_regions", placeholder="Toutes les régions")

        sel_regions = st.session_state["f_regions"]
        ref_r = ref_z if not sel_regions else ref_z[ref_z["nom_region"].isin(sel_regions)]
        labels = {r.code_dep: f"{r.code_dep} · {r.nom_dep}" for r in ref_r.itertuples()}
        st.session_state["f_deps"] = [d for d in st.session_state["f_deps"] if d in labels]
        st.multiselect(
            "Département",
            options=sorted(labels),
            format_func=lambda c: labels[c],
            key="f_deps",
            placeholder="Tous les départements",
        )
        st.button("↺ Réinitialiser les filtres", on_click=_reset_filters, args=(defaults,), width="stretch")
        st.divider()
        st.caption(
            "Données : liste des radars fixes (ministère de l'Intérieur, 12/2025) · "
            "population légale INSEE (via Etalab) · contours départementaux (France-GeoJSON, d'après l'IGN) simplifiés."
        )

    s = st.session_state
    f = Filters(
        years=tuple(s["f_years"]),
        types=tuple(s["f_types"]),
        vma=tuple(s["f_vma"]),
        zone=s["f_zone"],
        regions=tuple(s["f_regions"]),
        deps=tuple(s["f_deps"]),
    )
    st.session_state["filters"] = f
    return f


def current_filters() -> Filters:
    return st.session_state["filters"]


# ------------------------------------------------------------------ périmètre
def territory_codes(ref: pd.DataFrame, f: Filters) -> list[str]:
    r = ref
    if f.zone != "France entière":
        r = r[r["zone"] == f.zone]
    if f.regions:
        r = r[r["nom_region"].isin(f.regions)]
    if f.deps:
        r = r[r["code_dep"].isin(f.deps)]
    return r["code_dep"].tolist()


def describe_scope(f: Filters, ref: pd.DataFrame) -> str:
    if f.deps:
        names = ref.set_index("code_dep").loc[list(f.deps), "nom_dep"].tolist()
        return ", ".join(names) if len(names) <= 3 else f"{len(names)} départements"
    if f.regions:
        return ", ".join(f.regions) if len(f.regions) <= 2 else f"{len(f.regions)} régions"
    return f.zone


def build_scope(df: pd.DataFrame, ref: pd.DataFrame, f: Filters) -> Scope:
    in_types = df["type"].isin(f.types)
    in_vma = df["vma_classe"].isin(f.vma)
    in_period = df["annee"].between(*f.years)
    df_slice = df[in_types & in_vma & in_period]

    codes = territory_codes(ref, f)
    ref_scope = ref[ref["code_dep"].isin(codes)]
    in_terr = df["code_dep"].isin(codes)
    df_scope = df[in_types & in_vma & in_period & in_terr]
    df_scope_all_years = df[in_types & in_vma & in_terr]

    stats_nat = cached_dept_stats(df_slice, ref)
    stats_scope = stats_nat.loc[stats_nat.index.isin(codes)]

    nat = kpis.summary(df_slice, ref["population"].sum(), ref["superficie_km2"].sum())
    loc = kpis.summary(df_scope, ref_scope["population"].sum(), ref_scope["superficie_km2"].sum())
    return Scope(
        f=f, df_slice=df_slice, df_scope=df_scope, df_scope_all_years=df_scope_all_years,
        ref_scope=ref_scope, stats_nat=stats_nat, stats_scope=stats_scope, nat=nat, loc=loc,
        label=describe_scope(f, ref),
    )


def require_data(scope: Scope) -> None:
    """Arrête proprement la page si les filtres ne laissent aucun radar."""
    if scope.df_scope.empty:
        st.warning(
            "Aucun radar ne correspond à ces filtres. Élargissez la période, les types ou le territoire "
            "(ou utilisez « Réinitialiser les filtres »)."
        )
        st.stop()


# ------------------------------------------------------------------ présentation
CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1280px;}
h1, h2, h3 {letter-spacing: -0.01em;}
div[data-testid="stMetric"] {background:#f6f8fb; border:1px solid #e3e8ef; border-radius:10px; padding:10px 14px;}
[data-testid="stMetricLabel"] *, [data-testid="stMetricValue"] *, [data-testid="stMetricDelta"] *
  {white-space:normal !important; overflow:visible !important; text-overflow:clip !important;}
[data-testid="stMetricLabel"] p {font-size:0.82rem; color:#4a5568;}
[data-testid="stMetricLabel"] {min-height:2.3em; align-items:flex-start;}
div[data-testid="stMetricValue"] > div {font-size:1.75rem; line-height:1.25; white-space:normal; overflow:visible; text-overflow:clip;}
div[data-testid="stMetricDelta"] > div {white-space:normal; overflow:visible; text-overflow:clip; font-size:0.8rem; line-height:1.25;}
.story {border-left:4px solid #257de0; background:#f3f8ff; padding:10px 16px; border-radius:0 8px 8px 0; margin:6px 0 14px 0;}
.story b {color:#0e3d7e;}
.q {display:inline-block; background:#eef2f7; border-radius:999px; padding:2px 12px; font-size:0.82rem; color:#334155; margin:0 6px 6px 0;}
.fact {border-left:4px solid #00b894; background:#f1fbf8; padding:8px 14px; border-radius:0 8px 8px 0; margin:4px 0;}
.hyp {border-left:4px solid #f2a600; background:#fff9ec; padding:8px 14px; border-radius:0 8px 8px 0; margin:4px 0;}
.limit {border-left:4px solid #ec4647; background:#fff5f5; padding:10px 16px; border-radius:0 8px 8px 0; margin:6px 0;}
.small {font-size:0.85rem; color:#566;}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None, questions: list[str] | None = None) -> None:
    st.title(title)
    if subtitle:
        st.markdown(f"<div class='story'>{subtitle}</div>", unsafe_allow_html=True)
    if questions:
        st.markdown("".join(f"<span class='q'>❓ {q}</span>" for q in questions), unsafe_allow_html=True)


def scope_banner(scope: Scope) -> None:
    f = scope.f
    bits = [f"**Périmètre :** {scope.label}"]
    bits.append(f"**Période :** {f.years[0]}–{f.years[1]}")
    if len(f.types) < len(C.TYPE_ORDER):
        bits.append("**Types :** " + ", ".join(f.types))
    if len(f.vma) < len(C.VMA_CLASSES):
        bits.append(f"**VMA :** {len(f.vma)}/{len(C.VMA_CLASSES)} classes")
    st.caption(" · ".join(bits) + f" · **{len(scope.df_scope):,} radars**".replace(",", " "))


def get_scope():
    """Raccourci pour les pages : (scope, df complet, référentiel). Arrête la page si le périmètre est vide."""
    from . import data

    df, ref = data.load_radars(), data.load_ref()
    scope = build_scope(df, ref, current_filters())
    require_data(scope)
    return scope, df, ref
