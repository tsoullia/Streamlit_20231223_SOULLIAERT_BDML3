"""Calculs métier : KPIs, benchmarks, classements, scorecard, simulation.

Toutes les fonctions sont pures (DataFrame -> DataFrame / dict) : elles sont testables
indépendamment de Streamlit et mises en cache par les pages qui les appellent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

RECENT_YEARS = 3  # « récent » = les 3 dernières années du jeu (2023-2025)


# ------------------------------------------------------------------ statistiques par département
def dept_stats(df: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par département (y compris ceux sans radar) avec les mesures clés.

    - per100k      : radars pour 100 000 habitants
    - per1000km2   : radars pour 1 000 km²
    - part_ancien  : part des radars de 10 ans et plus
    - part_ng      : part des radars « nouvelle génération » (ETT + ETU)
    - part_recent  : part des radars mis en service sur les 3 dernières années
    """
    d = df.assign(recent=df["annee"] >= C.REFERENCE_YEAR - RECENT_YEARS + 1)
    g = d.groupby("code_dep", observed=True).agg(
        n=("id", "size"),
        age_moyen=("age_ans", "mean"),
        part_ancien=("parc_ancien", "mean"),
        part_ng=("nouvelle_generation", "mean"),
        part_recent=("recent", "mean"),
    )
    out = ref.set_index("code_dep").join(g)
    out["n"] = out["n"].fillna(0).astype(int)
    out["per100k"] = out["n"] / out["population"] * 1e5
    out["per1000km2"] = out["n"] / out["superficie_km2"] * 1000
    out["hab_par_radar"] = out["population"] / out["n"].replace(0, np.nan)
    return out


def region_stats(stats: pd.DataFrame) -> pd.DataFrame:
    """Agrège les statistiques départementales au niveau région (pondération par nombre de radars)."""
    s = stats.copy()
    for col in ["age_moyen", "part_ancien", "part_ng", "part_recent"]:
        s[col + "_w"] = s[col].fillna(0) * s["n"]
    g = s.groupby("nom_region").agg(
        n=("n", "sum"),
        population=("population", "sum"),
        superficie_km2=("superficie_km2", "sum"),
        **{c + "_w": (c + "_w", "sum") for c in ["age_moyen", "part_ancien", "part_ng", "part_recent"]},
    )
    for col in ["age_moyen", "part_ancien", "part_ng", "part_recent"]:
        g[col] = g[col + "_w"] / g["n"].replace(0, np.nan)
        g = g.drop(columns=col + "_w")
    g["per100k"] = g["n"] / g["population"] * 1e5
    g["per1000km2"] = g["n"] / g["superficie_km2"] * 1000
    return g


# ------------------------------------------------------------------ KPIs agrégés
def summary(df: pd.DataFrame, population: float, area_km2: float) -> dict:
    """KPIs d'un périmètre (ensemble de radars + population/surface du territoire correspondant)."""
    n = len(df)
    return {
        "n": n,
        "per100k": n / population * 1e5 if population else np.nan,
        "per1000km2": n / area_km2 * 1000 if area_km2 else np.nan,
        "age_moyen": df["age_ans"].mean() if n else np.nan,
        "age_median": df["age_ans"].median() if n else np.nan,
        "part_ancien": df["parc_ancien"].mean() if n else np.nan,
        "part_ng": df["nouvelle_generation"].mean() if n else np.nan,
        "population": population,
        "superficie_km2": area_km2,
    }


def yearly_counts(df: pd.DataFrame) -> pd.Series:
    years = range(int(df["annee"].min()), C.REFERENCE_YEAR + 1) if len(df) else []
    return df.groupby("annee").size().reindex(years, fill_value=0)


def yoy(df: pd.DataFrame, year: int = C.REFERENCE_YEAR) -> dict:
    """Mises en service de l'année N vs N-1 (variation absolue et relative)."""
    s = yearly_counts(df) if len(df) else pd.Series(dtype=int)
    cur = int(s.get(year, 0))
    prev = int(s.get(year - 1, 0))
    pct = (cur - prev) / prev if prev else np.nan
    return {"year": year, "cur": cur, "prev": prev, "diff": cur - prev, "pct": pct}


# ------------------------------------------------------------------ benchmark
INDICATORS = [
    ("per100k", "Radars pour 100 000 hab.", "dec"),
    ("per1000km2", "Radars pour 1 000 km²", "dec"),
    ("age_moyen", "Âge moyen du parc (ans)", "dec"),
    ("part_ancien", "Part des radars ≥ 10 ans", "pct"),
    ("part_ng", "Part « nouvelle génération » (ETT+ETU)", "pct"),
]


def benchmark_table(local: dict, national: dict) -> pd.DataFrame:
    """Valeur réelle | Benchmark | Écart | Variation (%) — exigence « comparison / benchmark » du sujet."""
    rows = []
    for key, label, kind in INDICATORS:
        v, b = local.get(key, np.nan), national.get(key, np.nan)
        rows.append(
            {
                "key": key,
                "Indicateur": label,
                "kind": kind,
                "Valeur réelle": v,
                "Benchmark (France entière)": b,
                "Écart": v - b if pd.notna(v) and pd.notna(b) else np.nan,
                "Variation (%)": (v - b) / b if pd.notna(v) and pd.notna(b) and b else np.nan,
            }
        )
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ anomalies et attendu
def iqr_flags(s: pd.Series) -> pd.DataFrame:
    """Valeurs atypiques selon la règle de Tukey (1,5 × IQR)."""
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return pd.DataFrame({"atypique": (s < lo) | (s > hi), "borne_basse": lo, "borne_haute": hi}, index=s.index)


def expected_vs_actual(stats: pd.DataFrame) -> tuple[pd.DataFrame, tuple[float, float]]:
    """Régression linéaire simple « nb de radars attendu = a × population + b ».

    L'écart (résidu) mesure si un département a plus / moins de radars que ce que sa seule
    population laisserait prévoir. C'est un repère statistique, pas une norme.
    """
    s = stats.dropna(subset=["population"]).copy()
    a, b = np.polyfit(s["population"], s["n"], 1)
    s["attendu"] = a * s["population"] + b
    s["ecart_attendu"] = s["n"] - s["attendu"]
    sd = s["ecart_attendu"].std(ddof=1)
    s["z_ecart"] = s["ecart_attendu"] / sd if sd else 0.0
    s["ratio_attendu"] = s["n"] / s["attendu"].where(s["attendu"] > 0)
    return s, (float(a), float(b))


# ------------------------------------------------------------------ scorecard composite
def _minmax(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    return (s - lo) / (hi - lo) if hi > lo else s * 0.0


def scorecard(
    df: pd.DataFrame,
    ref: pd.DataFrame,
    weights: dict,
    old_threshold: float = C.AGE_THRESHOLD,
    min_radars: int = 10,
) -> pd.DataFrame:
    """Indice composite de « priorité d'examen » par département (0–100).

    Composantes (toutes normalisées min-max sur les départements retenus, 0 = favorable, 1 = à examiner) :
      - ancienneté   : part des radars ayant au moins `old_threshold` ans
      - couverture   : 1 - densité (radars / 100 000 hab.)  → faible densité = à examiner
      - renouvellement : 1 - part des radars mis en service sur les 3 dernières années

    Les poids sont un CHOIX D'ANALYSTE (réglables), pas une vérité objective.
    """
    d = df.assign(
        ancien=df["age_ans"] >= old_threshold,
        recent=df["annee"] >= C.REFERENCE_YEAR - RECENT_YEARS + 1,
    )
    g = d.groupby("code_dep", observed=True).agg(
        n=("id", "size"), part_ancien=("ancien", "mean"), part_recent=("recent", "mean")
    )
    s = ref.set_index("code_dep").join(g, how="inner")
    s = s[s["n"] >= min_radars].copy()
    if s.empty:
        return s
    s["per100k"] = s["n"] / s["population"] * 1e5
    s["c_anciennete"] = _minmax(s["part_ancien"])
    s["c_couverture"] = 1 - _minmax(s["per100k"])
    s["c_renouvellement"] = 1 - _minmax(s["part_recent"])
    w = {k: max(float(v), 0.0) for k, v in weights.items()}
    tot = sum(w.values()) or 1.0
    s["w_anciennete"] = 100 * w["anciennete"] / tot * s["c_anciennete"]
    s["w_couverture"] = 100 * w["couverture"] / tot * s["c_couverture"]
    s["w_renouvellement"] = 100 * w["renouvellement"] / tot * s["c_renouvellement"]
    s["score"] = s[["w_anciennete", "w_couverture", "w_renouvellement"]].sum(axis=1)
    return s.sort_values("score", ascending=False)


# ------------------------------------------------------------------ simulation (what-if)
def renewal_projection(
    df: pd.DataFrame, threshold: float, pace_per_year: float, horizon: int = 25
) -> pd.DataFrame:
    """SIMULATION (non observée) : stock de radars ayant dépassé `threshold` ans, année après année.

    Hypothèses (affichées dans l'application) :
      - chaque année, `pace_per_year` radars anciens sont remplacés, les plus anciens d'abord ;
      - un remplacement = 1 radar neuf, qui ne franchira pas le seuil sur l'horizon étudié ;
      - aucun radar supplémentaire n'est ajouté ni retiré par ailleurs ;
      - le seuil d'ancienneté est une hypothèse (la durée de vie technique n'est pas dans les données).
    """
    ages = df["age_ans"].to_numpy()
    rows = []
    for t in range(horizon + 1):
        stock_sans_action = int((ages + t >= threshold).sum())
        remplaces = min(pace_per_year * t, stock_sans_action)
        rows.append(
            {
                "annee": C.REFERENCE_YEAR + t,
                "Sans remplacement": stock_sans_action,
                "Avec remplacement": max(stock_sans_action - remplaces, 0),
            }
        )
    return pd.DataFrame(rows)


def first_zero_year(proj: pd.DataFrame, col: str = "Avec remplacement"):
    z = proj[proj[col] <= 0]
    return int(z["annee"].iloc[0]) if len(z) else None
