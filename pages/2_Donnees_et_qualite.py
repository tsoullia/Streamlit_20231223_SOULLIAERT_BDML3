"""Page 2 · Données & qualité : source, nettoyage, validation, hypothèses documentées (CONTEXTE)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import charts, data, fmt, ui
from src import config as C

df = data.load_radars()
ref = data.load_ref()
q = data.load_quality()

ui.page_header(
    "Données, nettoyage et qualité",
    subtitle="<b>Contexte.</b> Que décrit le jeu de données, que vaut-il, et qu'a-t-on dû faire pour le rendre exploitable ? "
             "Cette page rend le travail de préparation <b>vérifiable</b> : chaque transformation est listée avec son ampleur.",
    questions=["D'où viennent les données ?", "Sont-elles fiables et complètes ?", "Quelles hypothèses ai-je posées ?"],
)

# ------------------------------------------------------------------ source
st.subheader("1 · Source et enrichissements")
c1, c2 = st.columns([1.2, 1])
with c1:
    st.markdown(
        """
| | |
|---|---|
| **Jeu principal** | *Liste des radars fixes en France* (décembre 2025) |
| **Producteur** | Ministère de l'Intérieur, via data.gouv.fr |
| **Licence** | Licence Ouverte / Open Licence 2.0 |
| **Mise à jour** | Annuelle (dernière : 30/12/2025) |
| **Contenu brut** | 1 ligne = 1 radar · 6 colonnes : numéro, type, date de mise en service, VMA, latitude, longitude |
| **Lien** | [data.gouv.fr/datasets/liste-des-radars-fixes-en-france](https://www.data.gouv.fr/datasets/liste-des-radars-fixes-en-france/) |
        """
    )
with c2:
    st.markdown(
        """
**Pourquoi enrichir ?** Le fichier brut ne contient **ni département, ni région, ni population** : impossible de
comparer des territoires sans cela. Deux sources publiques ont donc été ajoutées :

- **Contours des départements** : [france-geojson](https://github.com/gregoiredavid/france-geojson)
  (dérivés des contours administratifs de l'IGN, simplifiés) → rattachement géographique par *point-in-polygon*.
- **Population légale INSEE par commune**, agrégée par département via le paquet
  [@etalab/decoupage-administratif 6.1.0](https://www.npmjs.com/package/@etalab/decoupage-administratif)
  (Mayotte : recensement 2017). Les surfaces sont calculées sur les contours (projection équivalente).
        """
    )

# ------------------------------------------------------------------ indicateurs
st.subheader("2 · Indicateurs de qualité")
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Lignes lues", fmt.fr_int(q["lignes_brutes"]), border=True)
k2.metric("Doublons (id / ligne)", f"{q['doublons_identifiant']} / {q['doublons_lignes_completes']}", border=True,
          help="Aucun identifiant ni ligne en double.")
k3.metric("VMA manquante", fmt.fr_int(q["vma_manquante_total"]),
          delta=f"{fmt.fr_pct(q['vma_manquante_total'] / q['lignes_brutes'], 1)} des radars", delta_color="off", border=True)
k4.metric("Coordonnées hors bornes", fmt.fr_int(q["coordonnees_hors_bornes"]), border=True,
          help="Toutes les coordonnées sont dans l'emprise France entière (métropole + outre-mer).")
k5.metric("Radars rattachés à un département", fmt.fr_pct(1 - q["radars_non_rattaches"] / q["lignes_finales"], 0),
          delta=f"{q['rattachement_geographique'].get('dans le polygone', 0):,} dans le polygone".replace(",", " "),
          delta_color="off", border=True)

# ------------------------------------------------------------------ constats
st.subheader("3 · Constats, traitements et impact")
na = q["vma_manquante_par_type"]
issues = pd.DataFrame(
    [
        ("Encodage ISO-8859-1, séparateur « ; », espaces parasites dans les en-têtes (« VMA », « Longitude »)",
         "Fichier entier", "Lecture adaptée, en-têtes nettoyés, types forcés (dates, nombres).", "Aucun"),
        ("Aucun département ni région dans le fichier",
         f"{q['lignes_brutes']:,} radars".replace(",", " "),
         f"Jointure spatiale : {q['rattachement_geographique'].get('dans le polygone', 0):,} dans un polygone, "
         f"{q['rattachement_geographique'].get('plus proche département (≤ 15 km)', 0)} au plus proche (≤ 0,01 km).".replace(",", " "),
         "Permet toutes les analyses territoriales"),
        ("VMA manquante : **structurelle** pour les feux rouges (ETFR) et passages à niveau (ETPN), qui ne contrôlent pas une vitesse",
         f"ETFR {na.get('ETFR', 0)} + ETPN {na.get('ETPN', 0)}",
         "Conservée à vide, classée « Non applicable / non renseignée », jamais imputée.", "Exclue des analyses de VMA uniquement"),
        ("VMA manquante **non expliquée** pour certains radars nouvelle génération (ETT, ETU)",
         f"ETT {na.get('ETT', 0)} + ETU {na.get('ETU', 0)}",
         "Même traitement (pas d'imputation : inventer une vitesse serait faux).", "Léger sous-comptage dans les classes de VMA"),
        ("Identifiants hétérogènes (numériques vs préfixe « FE »)",
         f"{q['formats_identifiant']['numériques']:,} / {q['formats_identifiant']['préfixe FE']}".replace(",", " "),
         "Conservés en texte ; aucune signification supposée.", "Aucun"),
        ("Dates avec heure non nulle (la granularité utile est le jour)",
         f"{q['dates_avec_heure_non_nulle']} dates", "Heure ignorée, date normalisée au jour.", "Aucun"),
        ("Deux radars partagent les mêmes coordonnées",
         f"{q['doublons_coordonnees']} paires", "Conservés : identifiants différents (équipements distincts, ex. site mixte).", "Aucun"),
        ("La fiche annonce « France métropolitaine », mais le fichier contient des radars **outre-mer**",
         f"{q['radars_outre_mer']} radars", "Conservés ; filtre « Zone » pour les isoler. Mayotte : 0 radar.", "Évite d'exclure à tort ; densités calculées avec la population de chaque DOM"),
        ("VMA atypiques (30 et 60 km/h)",
         f"{q['vma_atypiques_30_60']} radars", "Vérifiées plausibles (zones 30, voies à 60) → conservées.", "Aucun"),
    ],
    columns=["Constat", "Ampleur", "Traitement", "Impact sur l'analyse"],
)
# Tableau markdown (et non st.dataframe) : le texte long reste lisible, retour à la ligne et gras compris.
_md = ["| " + " | ".join(issues.columns) + " |", "|" + "---|" * len(issues.columns)]
_md += ["| " + " | ".join(str(x).replace("|", "/") for x in row) + " |" for row in issues.itertuples(index=False)]
st.markdown("\n".join(_md))

g1, g2 = st.columns(2)
with g1:
    st.markdown("**VMA manquante par type de radar** (validation : le manque est concentré sur 4 types)")
    miss = pd.Series(na).reindex(C.TYPE_ORDER).dropna()
    totals = df.groupby("type", observed=True).size()
    fig = go.Figure(go.Bar(
        x=[C.TYPE_SHORT[t] for t in miss.index], y=miss.values,
        marker_color=[C.TYPE_COLORS[t] for t in miss.index], marker_line_color="white", marker_line_width=1.2,
        customdata=[totals[t] for t in miss.index],
        hovertemplate="<b>%{x}</b><br>%{y} sans VMA sur %{customdata} radars<extra></extra>"))
    fig.update_yaxes(title="Radars sans VMA")
    st.plotly_chart(charts.style(fig, 300, legend=False), width="stretch", theme=None)
with g2:
    st.markdown("**Rattachement géographique** (jointure spatiale)")
    rg = pd.Series(q["rattachement_geographique"]).rename("Radars").reset_index().rename(columns={"index": "Méthode"})
    st.dataframe(rg, hide_index=True, width="stretch")
    st.markdown("**Radars par zone**")
    st.dataframe(df.groupby("zone").size().rename("Radars").reset_index().rename(columns={"zone": "Zone"}),
                 hide_index=True, width="stretch")

# ------------------------------------------------------------------ hypothèses
st.subheader("4 · Hypothèses et variables construites")
st.markdown(
    f"""
| Variable | Définition | Nature |
|---|---|---|
| `age_ans` | (31/12/2025 − date de mise en service) / 365,25 | **Calcul** ; la date est celle de l'équipement *actuellement en place* |
| `parc_ancien` | `age_ans ≥ {C.AGE_THRESHOLD}` | **Hypothèse** : seuil arbitraire, la durée de vie technique n'est pas dans les données |
| `vma_classe` | ≤ 50 · 60–70 · 80–90 · 110–130 km/h · non applicable | **Regroupement** pour la lisibilité (urbain / route / autoroute) |
| `nouvelle_generation` | type ∈ {{ETT, ETU}} | **Classement** d'après la fiche data.gouv (« radar de nouvelle génération ») |
| `per100k`, `per1000km2` | radars ÷ population (ou surface) du département | **Calcul** ; population et surface = sources externes |
| `attendu` (page Comparaison) | droite de régression radars ~ population | **Repère statistique**, pas une norme |
| Score de priorité (page Scorecard) | somme pondérée de 3 composantes normalisées | **Choix d'analyste** : poids réglables et non objectifs |
    """
)

with st.expander("📖 Dictionnaire des types de radar"):
    st.dataframe(
        pd.DataFrame({"Code": list(C.TYPE_LABELS), "Libellé": list(C.TYPE_LABELS.values()),
                      "Radars": [int((df["type"] == t).sum()) for t in C.TYPE_LABELS],
                      "Première mise en service": [int(df.loc[df["type"] == t, "annee"].min()) for t in C.TYPE_LABELS]}),
        hide_index=True, width="stretch")
with st.expander("🔍 Avant / après nettoyage (aperçu)"):
    t1, t2 = st.tabs(["Fichier brut (8 premières lignes)", "Données nettoyées et enrichies"])
    with t1:
        st.dataframe(data.load_raw_preview(8), hide_index=True, width="stretch")
    with t2:
        st.dataframe(df.head(8), hide_index=True, width="stretch")
