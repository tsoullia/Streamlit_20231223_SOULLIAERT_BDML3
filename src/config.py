from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_CSV = DATA_DIR / "dataset.csv"                      # fichier brut data.gouv.fr (inchangé)
CLEAN_CSV = DATA_DIR / "radars_clean.csv"               # radars nettoyés + enrichis
REF_CSV = DATA_DIR / "departements_ref.csv"             # référentiel départements (pop., surface, région)
GEOJSON = DATA_DIR / "departements.geojson"             # contours simplifiés (carte choroplèthe)
QUALITY_JSON = DATA_DIR / "data_quality_report.json"    # rapport de qualité généré par le pipeline
CACHE_DIR = DATA_DIR / "_cache"                         # fichiers sources volumineux (non livrés)

# Date de référence pour l'âge du parc : dernière mise à jour du jeu (30/12/2025)
REFERENCE_DATE = "2025-12-31"
REFERENCE_YEAR = 2025

# ---------------------------------------------------------------- Types de radar
# Libellés d'après la fiche data.gouv.fr (ministère de l'Intérieur).
TYPE_LABELS = {
    "ETF": "ETF · Vitesse fixe classique",
    "ETD": "ETD · Vitesse discriminant (VL/PL)",
    "ETT": "ETT · Tourelle (nouvelle génération)",
    "ETFR": "ETFR · Feu rouge",
    "ETU": "ETU · Urbain (nouvelle génération)",
    "ETVM": "ETVM · Vitesse moyenne",
    "ETPN": "ETPN · Passage à niveau",
}
TYPE_SHORT = {
    "ETF": "ETF classique",
    "ETD": "ETD discriminant",
    "ETT": "ETT tourelle",
    "ETFR": "ETFR feu rouge",
    "ETU": "ETU urbain",
    "ETVM": "ETVM vitesse moyenne",
    "ETPN": "ETPN passage à niveau",
}
NOUVELLE_GENERATION = ["ETT", "ETU"]
# Ordre fixe = ordre des « slots » de la palette catégorielle validée (jamais cyclé).
TYPE_ORDER = ["ETF", "ETD", "ETT", "ETFR", "ETU", "ETVM", "ETPN"]

# Palette catégorielle validée (colorblind-safe, adjacent ΔE >= 8) — mode clair.
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
TYPE_COLORS = {t: c for t, c in zip(TYPE_ORDER, CATEGORICAL)}
TYPE_LABEL_COLORS = {TYPE_LABELS[t]: TYPE_COLORS[t] for t in TYPE_ORDER}
TYPE_SHORT_COLORS = {TYPE_SHORT[t]: TYPE_COLORS[t] for t in TYPE_ORDER}

# Rampe séquentielle (bleu, clair -> foncé) pour les magnitudes (choroplèthe, heatmap).
SEQUENTIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
# Palette divergente bleu <-> rouge, milieu gris neutre (écart à un benchmark).
DIVERGING = ["#1757ac", "#6aabf1", "#efefef", "#f08a8a", "#c0292a"]

INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e6e6e6"
ACCENT = "#257de0"
NEUTRAL = "#b9bdc4"

# ---------------------------------------------------------------- VMA
VMA_NA = "Non applicable / non renseignée"
VMA_CLASSES = [
    "≤ 50 km/h (urbain)",
    "60–70 km/h",
    "80–90 km/h (routes)",
    "110–130 km/h (autoroutes)",
    VMA_NA,
]

# ---------------------------------------------------------------- Âge
AGE_BINS = [-0.01, 4.99, 9.99, 14.99, 100]
AGE_LABELS = ["0–4 ans", "5–9 ans", "10–14 ans", "15 ans et +"]
AGE_THRESHOLD = 10  # seuil « parc ancien » (hypothèse d'analyste, voir README)

OUTRE_MER_CODES = ["971", "972", "973", "974", "976"]
