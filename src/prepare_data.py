"""Pipeline de préparation des données (ETL).

    python -m src.prepare_data

Entrée  : data/dataset.csv  (« Liste des radars fixes en France », data.gouv.fr, 12/2025)
Sorties : data/radars_clean.csv, data/departements_ref.csv,
          data/departements.geojson, data/data_quality_report.json

Étapes
  1. Lecture robuste du CSV brut (ISO-8859-1, séparateur « ; », en-têtes avec espaces parasites).
  2. Typage + contrôles de qualité (doublons, valeurs manquantes, coordonnées, dates, VMA).
  3. Rattachement de chaque radar à un département par jointure spatiale (point-in-polygon),
     car le fichier brut ne contient NI département NI région.
  4. Enrichissement avec un référentiel (population, surface, région) pour pouvoir
     calculer des densités comparables entre territoires.
  5. Création des variables dérivées (âge, tranche d'âge, classe de VMA, zone…).

Les sources de référence volumineuses (contours détaillés, communes) sont téléchargées dans
data/_cache/ si elles sont absentes ; ce dossier n'est pas nécessaire pour LANCER l'application.
Dépendances supplémentaires du pipeline : shapely, pyproj (voir requirements-dev.txt).
"""
from __future__ import annotations

import json
import urllib.request

import numpy as np
import pandas as pd

from src import config as C

GEOJSON_URL = (
    "https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/"
    "departements-avec-outre-mer.geojson"
)
ETALAB_BASE = "https://cdn.jsdelivr.net/npm/@etalab/decoupage-administratif@6.1.0/data/"
SIMPLIFY_TOLERANCE_DEG = 0.004      # ≈ 400 m : suffisant pour une carte nationale
MAX_NEAREST_KM = 15                 # au-delà, un radar est considéré « non rattachable »


# ----------------------------------------------------------------------------- utilitaires
def _download(url: str, dest) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  ↓ téléchargement {url}")
    urllib.request.urlretrieve(url, dest)


def ensure_reference_sources() -> dict:
    """Retourne les chemins des sources de référence, en les téléchargeant si besoin."""
    paths = {
        "geojson": C.CACHE_DIR / "departements_avec_outre_mer.geojson",
        "communes": C.CACHE_DIR / "communes.json",
        "departements": C.CACHE_DIR / "departements.json",
        "regions": C.CACHE_DIR / "regions.json",
    }
    if not paths["geojson"].exists():
        _download(GEOJSON_URL, paths["geojson"])
    for key in ("communes", "departements", "regions"):
        if not paths[key].exists():
            _download(ETALAB_BASE + f"{key}.json", paths[key])
    return paths


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dl = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


# ----------------------------------------------------------------------------- référentiel
def build_reference(paths: dict):
    """Construit le référentiel départements + GeoJSON simplifié.

    Retourne (ref_df, geoms_by_code, simplified_geojson_dict).
    """
    from pyproj import Transformer
    from shapely.geometry import mapping, shape
    from shapely.ops import transform

    gj = json.load(open(paths["geojson"], encoding="utf-8"))
    deps_meta = {d["code"]: d for d in json.load(open(paths["departements"], encoding="utf-8"))}
    regs = {r["code"]: r["nom"] for r in json.load(open(paths["regions"], encoding="utf-8"))}
    communes = json.load(open(paths["communes"], encoding="utf-8"))

    # Population municipale par département = somme des communes « actuelles ».
    pop = {}
    for c in communes:
        if c.get("type") == "commune-actuelle" and c.get("departement"):
            pop[c["departement"]] = pop.get(c["departement"], 0) + (c.get("population") or 0)

    rows, geoms, simple_features = [], {}, []
    for feat in gj["features"]:
        code, nom = feat["properties"]["code"], feat["properties"]["nom"]
        geom = shape(feat["geometry"])
        geoms[code] = geom
        # Surface : projection équivalente (Lambert azimutal) centrée sur le département.
        c = geom.representative_point()
        tr = Transformer.from_crs(
            "EPSG:4326",
            f"+proj=laea +lat_0={c.y} +lon_0={c.x} +datum=WGS84 +units=m",
            always_xy=True,
        )
        area_km2 = transform(tr.transform, geom).area / 1e6
        meta = deps_meta.get(code, {})
        rows.append(
            {
                "code_dep": code,
                "nom_dep": nom,
                "code_region": meta.get("region"),
                "nom_region": regs.get(meta.get("region"), nom if code in C.OUTRE_MER_CODES else None),
                "zone": "Outre-mer" if code in C.OUTRE_MER_CODES else "Métropole",
                "population": pop.get(code),
                "superficie_km2": round(area_km2, 1),
                "centre_lat": round(c.y, 4),
                "centre_lon": round(c.x, 4),
            }
        )
        simp = geom.simplify(SIMPLIFY_TOLERANCE_DEG, preserve_topology=True)
        simple_features.append(
            {
                "type": "Feature",
                "properties": {"code": code, "nom": nom},
                "geometry": _round_geom(mapping(simp), 4),
            }
        )
    ref = pd.DataFrame(rows).sort_values("code_dep").reset_index(drop=True)
    return ref, geoms, {"type": "FeatureCollection", "features": simple_features}


def _round_geom(geom: dict, nd: int) -> dict:
    def rnd(x):
        return [round(x[0], nd), round(x[1], nd)] if isinstance(x[0], (int, float)) else [rnd(i) for i in x]

    return {"type": geom["type"], "coordinates": rnd(geom["coordinates"])}


# ----------------------------------------------------------------------------- jointure spatiale
def assign_departments(df: pd.DataFrame, geoms: dict) -> pd.DataFrame:
    """Affecte un code département à chaque radar (point-in-polygon, repli « plus proche voisin »)."""
    from shapely import STRtree
    from shapely.geometry import Point
    from shapely.ops import nearest_points

    codes = list(geoms.keys())
    tree = STRtree([geoms[c] for c in codes])
    pts = [Point(lon, lat) for lon, lat in zip(df["lon"], df["lat"])]

    code_dep = [None] * len(df)
    match = ["non rattaché"] * len(df)
    dist_km = [np.nan] * len(df)

    pairs = tree.query(pts, predicate="within")  # [[idx_point],[idx_geom]]
    for pi, gi in zip(pairs[0], pairs[1]):
        if code_dep[pi] is None:
            code_dep[pi] = codes[gi]
            match[pi] = "dans le polygone"
            dist_km[pi] = 0.0

    # Radars hors polygone (littoral / frontière avec contours simplifiés) -> plus proche département.
    for i, p in enumerate(pts):
        if code_dep[i] is not None:
            continue
        gi = int(tree.nearest(p))
        q = nearest_points(p, geoms[codes[gi]])[1]
        d = float(haversine_km(p.y, p.x, q.y, q.x))
        dist_km[i] = round(d, 2)
        if d <= MAX_NEAREST_KM:
            code_dep[i] = codes[gi]
            match[i] = f"plus proche département (≤ {MAX_NEAREST_KM} km)"
    out = df.copy()
    out["code_dep"] = code_dep
    out["geo_match"] = match
    out["geo_dist_km"] = dist_km
    return out


# ----------------------------------------------------------------------------- nettoyage
def read_raw() -> pd.DataFrame:
    raw = pd.read_csv(C.RAW_CSV, sep=";", encoding="latin-1", dtype=str)
    raw.columns = [c.strip() for c in raw.columns]
    return raw


def clean_and_validate(raw: pd.DataFrame):
    """Typage + indicateurs de qualité. Retourne (df, rapport)."""
    q: dict = {}
    q["lignes_brutes"] = int(len(raw))
    q["colonnes_brutes"] = list(raw.columns)

    df = pd.DataFrame(
        {
            "id": raw["Numéro de radar"].str.strip(),
            "type": raw["Type de radar"].str.strip().str.upper(),
            "date_raw": raw["Date de mise en service"].str.strip(),
            "vma": pd.to_numeric(raw["VMA"].str.strip(), errors="coerce"),
            "lat": pd.to_numeric(raw["Latitude"].str.strip(), errors="coerce"),
            "lon": pd.to_numeric(raw["Longitude"].str.strip(), errors="coerce"),
        }
    )

    # --- complétude / doublons
    q["valeurs_manquantes"] = {k: int(v) for k, v in df.isna().sum().items() if k != "date_raw"}
    q["doublons_identifiant"] = int(df["id"].duplicated().sum())
    q["doublons_lignes_completes"] = int(df.duplicated().sum())
    q["doublons_coordonnees"] = int(df.duplicated(["lat", "lon"]).sum())
    q["formats_identifiant"] = {
        "numériques": int(df["id"].str.fullmatch(r"\d+").sum()),
        "préfixe FE": int(df["id"].str.startswith("FE").sum()),
    }

    # --- types de radar
    q["types_inconnus"] = sorted(set(df["type"]) - set(C.TYPE_LABELS))
    q["repartition_types"] = df["type"].value_counts().to_dict()

    # --- dates
    df["date_mise_service"] = pd.to_datetime(df["date_raw"], format="%d/%m/%Y %H:%M", errors="coerce")
    q["dates_invalides"] = int(df["date_mise_service"].isna().sum())
    q["date_min"] = str(df["date_mise_service"].min().date())
    q["date_max"] = str(df["date_mise_service"].max().date())
    q["dates_futures"] = int((df["date_mise_service"] > pd.Timestamp(C.REFERENCE_DATE)).sum())
    q["dates_avec_heure_non_nulle"] = int((df["date_mise_service"].dt.normalize() != df["date_mise_service"]).sum())
    df["date_mise_service"] = df["date_mise_service"].dt.normalize()
    df = df.drop(columns="date_raw")

    # --- VMA : manquantes « structurelles » (type sans notion de vitesse) ou à vérifier
    na_by_type = df[df["vma"].isna()].groupby("type").size()
    q["vma_manquante_par_type"] = {k: int(v) for k, v in na_by_type.items()}
    q["vma_manquante_total"] = int(df["vma"].isna().sum())
    q["vma_valeurs"] = {str(int(k)): int(v) for k, v in df["vma"].value_counts().sort_index().items()}
    q["vma_atypiques_30_60"] = int(df["vma"].isin([30, 60]).sum())

    # --- coordonnées : bornes France entière (métropole + DOM)
    in_france = df["lat"].between(-22, 52) & df["lon"].between(-62, 56)
    q["coordonnees_hors_bornes"] = int((~in_france).sum())
    return df, q


def add_derived(df: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    df = df.merge(ref.drop(columns=["centre_lat", "centre_lon"]), on="code_dep", how="left")
    df["type_label"] = df["type"].map(C.TYPE_LABELS)
    df["type_court"] = df["type"].map(C.TYPE_SHORT)
    df["nouvelle_generation"] = df["type"].isin(C.NOUVELLE_GENERATION)
    df["annee"] = df["date_mise_service"].dt.year.astype(int)
    ref_date = pd.Timestamp(C.REFERENCE_DATE)
    df["age_ans"] = ((ref_date - df["date_mise_service"]).dt.days / 365.25).round(2)
    df["tranche_age"] = pd.cut(df["age_ans"], bins=C.AGE_BINS, labels=C.AGE_LABELS)
    df["parc_ancien"] = df["age_ans"] >= C.AGE_THRESHOLD

    def vma_class(v):
        if pd.isna(v):
            return C.VMA_NA
        if v <= 50:
            return C.VMA_CLASSES[0]
        if v <= 70:
            return C.VMA_CLASSES[1]
        if v <= 90:
            return C.VMA_CLASSES[2]
        return C.VMA_CLASSES[3]

    df["vma_classe"] = df["vma"].map(vma_class)
    cols = [
        "id", "type", "type_court", "type_label", "nouvelle_generation", "date_mise_service", "annee",
        "age_ans", "tranche_age", "parc_ancien", "vma", "vma_classe", "lat", "lon",
        "code_dep", "nom_dep", "code_region", "nom_region", "zone", "geo_match", "geo_dist_km",
    ]
    return df[cols].sort_values(["date_mise_service", "id"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- main
def main() -> None:
    print("1/5 Lecture et validation du fichier brut")
    raw = read_raw()
    df, quality = clean_and_validate(raw)

    print("2/5 Référentiel départements (contours, population, surface)")
    paths = ensure_reference_sources()
    ref, geoms, simple_gj = build_reference(paths)

    print("3/5 Jointure spatiale radar -> département")
    df = assign_departments(df, geoms)
    quality["rattachement_geographique"] = df["geo_match"].value_counts().to_dict()
    quality["rattachement_distance_max_km"] = float(df["geo_dist_km"].max())

    print("4/5 Variables dérivées")
    df = add_derived(df, ref)
    unmatched = df["code_dep"].isna().sum()
    quality["radars_non_rattaches"] = int(unmatched)
    quality["radars_outre_mer"] = int((df["zone"] == "Outre-mer").sum())
    quality["radars_metropole"] = int((df["zone"] == "Métropole").sum())
    quality["departements_sans_radar"] = sorted(set(ref["code_dep"]) - set(df["code_dep"].dropna()))
    quality["lignes_finales"] = int(len(df))
    quality["population_totale_referentiel"] = int(ref["population"].sum())
    quality["sources_reference"] = {
        "contours": "gregoiredavid/france-geojson (departements-avec-outre-mer.geojson)",
        "population_regions": "@etalab/decoupage-administratif 6.1.0 (population municipale INSEE par commune)",
    }

    print("5/5 Écriture des fichiers")
    df.to_csv(C.CLEAN_CSV, index=False, encoding="utf-8")
    ref.to_csv(C.REF_CSV, index=False, encoding="utf-8")
    with open(C.GEOJSON, "w", encoding="utf-8") as f:
        json.dump(simple_gj, f, ensure_ascii=False, separators=(",", ":"))
    with open(C.QUALITY_JSON, "w", encoding="utf-8") as f:
        json.dump(quality, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n✔ {len(df)} radars · {int(unmatched)} non rattachés · {len(ref)} départements")
    print(f"✔ GeoJSON simplifié : {C.GEOJSON.stat().st_size / 1024:.0f} Ko")


if __name__ == "__main__":
    main()
