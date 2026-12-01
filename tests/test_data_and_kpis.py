"""Tests de cohérence des données et des calculs de KPIs (pas besoin de Streamlit).

    pip install -r requirements-dev.txt && pytest
"""
import numpy as np
import pandas as pd
import pytest

from src import config as C
from src import kpis


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(C.CLEAN_CSV, parse_dates=["date_mise_service"], dtype={"code_dep": str, "code_region": str, "id": str})


@pytest.fixture(scope="module")
def ref():
    return pd.read_csv(C.REF_CSV, dtype={"code_dep": str, "code_region": str})


# ---------------------------------------------------------------- données
def test_no_row_lost_between_raw_and_clean(df):
    raw = pd.read_csv(C.RAW_CSV, sep=";", encoding="latin-1", dtype=str)
    assert len(raw) == len(df) == 3309


def test_identifiers_unique_and_departments_assigned(df, ref):
    assert df["id"].is_unique
    assert df["code_dep"].notna().all()
    assert set(df["code_dep"]) <= set(ref["code_dep"])


def test_dates_and_ages_are_coherent(df):
    assert df["date_mise_service"].min() >= pd.Timestamp("2003-01-01")
    assert df["date_mise_service"].max() <= pd.Timestamp(C.REFERENCE_DATE)
    assert (df["age_ans"] >= 0).all()
    assert (df["annee"] == df["date_mise_service"].dt.year).all()


def test_vma_missing_is_structural_for_red_light_and_level_crossing(df):
    assert df.loc[df["type"].isin(["ETFR", "ETPN"]), "vma"].isna().all()
    assert df.loc[df["vma"].notna(), "vma"].between(30, 130).all()


# ---------------------------------------------------------------- KPIs
def test_dept_stats_sums_to_national_total(df, ref):
    st = kpis.dept_stats(df, ref)
    assert st["n"].sum() == len(df)
    assert len(st) == len(ref) == 101
    paris = st.loc["75"]
    assert paris["per100k"] == pytest.approx(paris["n"] / paris["population"] * 1e5)


def test_summary_national_density(df, ref):
    nat = kpis.summary(df, ref["population"].sum(), ref["superficie_km2"].sum())
    assert nat["n"] == 3309
    assert nat["per100k"] == pytest.approx(3309 / ref["population"].sum() * 1e5)
    assert 4.5 < nat["per100k"] < 5.2


def test_yoy_2025_vs_2024(df):
    y = kpis.yoy(df, 2025)
    assert (y["cur"], y["prev"], y["diff"]) == (102, 202, -100)
    assert y["pct"] == pytest.approx(-100 / 202)


def test_benchmark_gap_and_variation_are_consistent(df, ref):
    nat = kpis.summary(df, ref["population"].sum(), ref["superficie_km2"].sum())
    oise = kpis.summary(df[df["code_dep"] == "60"], *ref.loc[ref["code_dep"] == "60", ["population", "superficie_km2"]].iloc[0])
    b = kpis.benchmark_table(oise, nat)
    assert np.allclose(b["Écart"], b["Valeur réelle"] - b["Benchmark (France entière)"])
    assert np.allclose(b["Variation (%)"], b["Écart"] / b["Benchmark (France entière)"])


def test_expected_vs_actual_residuals_sum_to_zero(df, ref):
    exp, (a, _) = kpis.expected_vs_actual(kpis.dept_stats(df, ref))
    assert a > 0  # plus d'habitants -> plus de radars
    assert exp["ecart_attendu"].sum() == pytest.approx(0, abs=1e-6)  # propriété des moindres carrés avec constante
    assert exp["ecart_attendu"].idxmax() == "60"  # l'Oise


def test_scorecard_is_bounded_and_invariant_to_weight_scale(df, ref):
    w = {"anciennete": 40, "couverture": 30, "renouvellement": 30}
    s1 = kpis.scorecard(df, ref, w)
    s2 = kpis.scorecard(df, ref, {k: 2 * v for k, v in w.items()})
    assert s1["score"].between(0, 100).all()
    assert list(s1.index) == list(s2.index)
    assert (s1["n"] >= 10).all()


def test_renewal_projection_logic(df):
    p = kpis.renewal_projection(df, 10, 100, 25)
    assert p["Sans remplacement"].iloc[0] == int((df["age_ans"] >= 10).sum())
    assert (p["Avec remplacement"] <= p["Sans remplacement"]).all()
    assert (p["Avec remplacement"] >= 0).all()


def test_iqr_flags_detect_obvious_outlier():
    s = pd.Series([1, 2, 2, 3, 3, 3, 4, 4, 100])
    assert kpis.iqr_flags(s)["atypique"].iloc[-1]
