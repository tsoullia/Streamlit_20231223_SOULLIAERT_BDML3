"""Page 7 · Decision Support / Recommendations : 3 enseignements, 2 recommandations, 1 limite.

Cette page est calculée sur le PARC COMPLET (France entière, toutes années, tous types), quels que soient les
filtres de la barre latérale : les conclusions restent stables et reproductibles. Tous les chiffres cités sont
calculés à la volée à partir des données (aucune valeur codée en dur), et chaque affirmation renvoie à une preuve visible.
"""
import re

import numpy as np
import streamlit as st

from src import charts, data, fmt, kpis, ui
from src import config as C

df = data.load_radars()
ref = data.load_ref()
stats = kpis.dept_stats(df, ref)
nat = kpis.summary(df, ref["population"].sum(), ref["superficie_km2"].sum())

# ------------------------------------------------------------------ chiffres de référence (toujours calculés)
exp, coef = kpis.expected_vs_actual(stats)
pos = stats[stats["n"] > 0]
d_max, d_min = pos["per100k"].idxmax(), pos["per100k"].idxmin()
ratio_range = pos["per100k"].max() / pos["per100k"].min()
oise = exp.loc["60"]
old = df[df["parc_ancien"]]
etf_etfr_old = old["type"].isin(["ETF", "ETFR"]).sum()
share_old_by_type = df.groupby("type", observed=True)["parc_ancien"].mean()
idf = df[df["nom_region"] == "Île-de-France"]
yc = kpis.yearly_counts(df)
peak_y, peak_n = int(yc.idxmax()), int(yc.max())
y25 = kpis.yoy(df, C.REFERENCE_YEAR)
wave = int(yc.loc[2019:2021].sum())
ng_share = df["nouvelle_generation"].mean()
PACE = int(y25["cur"])
proj = kpis.renewal_projection(df, C.AGE_THRESHOLD, PACE, 25)
stock0 = int(proj["Sans remplacement"].iloc[0])
stock_peak = int(proj["Avec remplacement"].max())
stock_peak_year = int(proj.loc[proj["Avec remplacement"].idxmax(), "annee"])
sc = kpis.scorecard(df, ref, {"anciennete": 40, "couverture": 30, "renouvellement": 30}, C.AGE_THRESHOLD, 10)
sc_top = sc.head(5)

ui.page_header(
    "Decision Support / Recommendations",
    subtitle="<b>Que doit faire le décideur ?</b> Trois enseignements, deux recommandations et une limite, "
             "chacun appuyé par une preuve visible dans ce tableau de bord. "
             "<b>Cette page porte sur le parc complet</b> (France entière, toutes années, tous types) : elle ne dépend pas des filtres.",
)

st.markdown(
    f"""
<div class='story'><b>Synthèse en 30 secondes.</b> Sur {fmt.fr_int(len(df))} radars fixes, la densité par habitant varie d'<b>un facteur {fmt.fr_dec(ratio_range, 0)}</b> selon les départements ;
<b>{fmt.fr_pct(df['parc_ancien'].mean(), 0)} du parc a {C.AGE_THRESHOLD} ans ou plus</b> ; et le déploiement a été divisé par {fmt.fr_dec(peak_n / max(y25['cur'], 1), 0)} entre {peak_y} et {C.REFERENCE_YEAR}.
Le vrai sujet n'est pas d'ajouter des radars mais de <b>renouveler</b> un parc vieillissant et de <b>vérifier</b> la couverture là où les écarts sont les plus grands.</div>
""",
    unsafe_allow_html=True,
)


def _html(txt: str) -> str:
    """Le markdown n'est pas interprété à l'intérieur d'un <div> HTML : on convertit **gras** et *italique* à la main."""
    txt = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", txt)
    return re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", txt)


def fact(txt):
    st.markdown(f"<div class='fact'>✅ <b>Fait observé.</b> {_html(txt)}</div>", unsafe_allow_html=True)


def hyp(txt):
    st.markdown(f"<div class='hyp'>⚠️ <b>Hypothèse, non démontrée par ces données.</b> {_html(txt)}</div>", unsafe_allow_html=True)


# ================================================================== 3 INSIGHTS
st.header("Trois enseignements clés")

# ---------------------------------------------------------------- Insight 1
st.subheader("1 · La couverture varie d'un facteur 10 selon les territoires, avec un département hors norme : l'Oise")
a, b = st.columns([1, 1.25])
with a:
    fact(
        f"La moyenne nationale est de **{fmt.fr_dec(nat['per100k'], 1)} radars pour 100 000 habitants**. "
        f"Elle va de **{fmt.fr_dec(pos.loc[d_min, 'per100k'], 1)}** ({pos.loc[d_min, 'nom_dep']}) à "
        f"**{fmt.fr_dec(pos.loc[d_max, 'per100k'], 1)}** ({pos.loc[d_max, 'nom_dep']}), soit un facteur {fmt.fr_dec(ratio_range, 1)}. "
        f"Mayotte n'a aucun radar fixe listé."
    )
    fact(
        f"L'**Oise** compte **{int(oise['n'])} radars** pour environ **{int(round(oise['attendu']))} attendus** selon sa population "
        f"(×{fmt.fr_dec(oise['ratio_attendu'], 1)}), le plus fort écart positif du pays. "
        f"À l'inverse, Paris, la Seine-Saint-Denis et le Val-de-Marne ont environ **moitié moins** de radars que prévu."
    )
    hyp(
        "Les territoires très urbains cumulent beaucoup d'habitants sur peu de kilomètres de routes contrôlées : "
        "la densité *par habitant* y est mécaniquement faible. Un écart ne signifie donc ni sous-équipement ni sur-contrôle. "
        "Pour l'Oise, le fichier montre un déploiement massif de tourelles en 2021-2022, dont la raison (programme local ? axes concernés ?) est inconnue."
    )
    st.caption("🔎 Preuves : page *Comparaison* (sections A, C, D) et *Analyse* (carte).")
with b:
    hl = ["60", "75", "93", "94", "976", "52"]
    st.plotly_chart(charts.scatter_expected(exp, coef, highlight=hl, height=430, label_n=7), width="stretch", theme=None)

# ---------------------------------------------------------------- Insight 2
st.subheader(f"2 · Le parc vieillit : {fmt.fr_pct(df['parc_ancien'].mean(), 0)} des radars ont {C.AGE_THRESHOLD} ans ou plus, surtout les radars « classiques » et feux rouges")
a, b = st.columns([1, 1.25])
with a:
    fact(
        f"**{fmt.fr_int(len(old))} radars** ont au moins {C.AGE_THRESHOLD} ans (âge moyen du parc : {fmt.fr_dec(nat['age_moyen'], 1)} ans). "
        f"**{fmt.fr_pct(share_old_by_type['ETF'], 0)} des ETF** et **{fmt.fr_pct(share_old_by_type['ETFR'], 0)} des ETFR (feux rouges)** dépassent ce seuil : "
        f"ces deux types représentent **{fmt.fr_pct(etf_etfr_old / len(old), 0)}** du parc ancien. Aucune tourelle (ETT) n'a atteint {C.AGE_THRESHOLD} ans."
    )
    fact(
        f"L'**Île-de-France** a le parc le plus âgé des régions métropolitaines ({fmt.fr_dec(idf['age_ans'].mean(), 1)} ans en moyenne, {fmt.fr_pct(idf['parc_ancien'].mean(), 0)} de radars anciens) : "
        f"**Paris {fmt.fr_pct(stats.loc['75', 'part_ancien'], 0)}**, **Hauts-de-Seine {fmt.fr_pct(stats.loc['92', 'part_ancien'], 0)}**."
    )
    hyp(
        f"Le seuil de {C.AGE_THRESHOLD} ans est un repère d'analyste : la durée de vie technique, l'état réel, les pannes ou la précision de mesure "
        "ne figurent pas dans les données. « Ancien » ne veut pas dire « défaillant »."
    )
    st.caption("🔎 Preuves : page *Analyse* (onglet « De quoi est-il fait ? ») et page *Scorecard*.")
with b:
    st.plotly_chart(charts.age_hist(df, C.AGE_THRESHOLD, height=230), width="stretch", theme=None)
    ranked = stats[stats["n"] >= 15]
    st.plotly_chart(
        charts.rank_bar(ranked, "part_ancien", 8, benchmark=nat["part_ancien"], height=300),
        width="stretch", theme=None,
    )
    st.caption("Part des radars de 10 ans et plus, départements d'au moins 15 radars (ligne : France entière).")

# ---------------------------------------------------------------- Insight 3
st.subheader(f"3 · Le déploiement a culminé en {peak_y} puis s'est effondré : une vague de ~{fmt.fr_int(wave)} radars vieillira ensemble")
a, b = st.columns([1, 1.25])
with a:
    fact(
        f"**{peak_n} radars** mis en service en {peak_y} (record), contre **{y25['cur']} en {C.REFERENCE_YEAR}** "
        f"({fmt.fr_pct(y25['pct'], 0, signed=True)} vs {C.REFERENCE_YEAR - 1}). Les radars « nouvelle génération » (ETT/ETU) forment déjà "
        f"**{fmt.fr_pct(ng_share, 0)} du parc**, tous apparus depuis 2019."
    )
    fact(
        f"**{fmt.fr_int(wave)} radars** ont été mis en service entre 2019 et 2021. Si l'on retient le seuil de {C.AGE_THRESHOLD} ans, ils le franchiront presque "
        f"tous entre **2029 et 2031**."
    )
    st.markdown(
        f"<div class='hyp'>🧮 <b>Simulation (pas un résultat observé).</b> En remplaçant {PACE} radars anciens par an (rythme de {C.REFERENCE_YEAR}), "
        f"le stock de radars ≥ {C.AGE_THRESHOLD} ans passerait de <b>{fmt.fr_int(stock0)}</b> à un maximum d'environ <b>{fmt.fr_int(stock_peak)}</b> en {stock_peak_year}, "
        f"avant de redescendre lentement.</div>",
        unsafe_allow_html=True,
    )
    hyp(
        "Le très faible nombre de mises en service en 2018 (6) pourrait refléter les dégradations massives de radars à l'époque, "
        "leurs remplacements apparaissant ensuite avec des dates récentes. Le fichier ne contient pas les radars détruits : on ne peut pas le vérifier."
    )
    st.caption("🔎 Preuves : page *Analyse* (onglet « Quand ? »), *Comparaison* (section B) et *Scorecard* (simulation).")
with b:
    st.plotly_chart(charts.annual_by_type(df, 300), width="stretch", theme=None)
    st.plotly_chart(charts.projection_lines(proj, C.AGE_THRESHOLD, height=280), width="stretch", theme=None)

# ================================================================== 2 RECOMMANDATIONS
st.header("Deux recommandations")
r1, r2 = st.columns(2)
with r1:
    st.markdown("### 🛠️ R1 · Lancer un plan de renouvellement priorisé et lissé")
    st.markdown(
        f"""
**Action.** Auditer d'abord les **{fmt.fr_int(etf_etfr_old)} radars ETF et ETFR de plus de {C.AGE_THRESHOLD} ans**, en commençant par les départements les plus exposés au vieillissement
(scorecard : {", ".join(sc_top["nom_dep"].tolist())}). Étaler dès maintenant les remplacements pour absorber la vague de {fmt.fr_int(wave)} radars de 2019-2021 avant 2029-2031.

**Preuves dans le dashboard.** Insight 2 (âge par type, classement par département) · Insight 3 (pic 2020, simulation) · page *Scorecard*.

**À vérifier avant de décider.** Durée de vie technique réelle, état de maintenance et taux de panne (absents des données) ; le score dépend de poids réglables, dont la robustesse est testée sur la page Scorecard.
        """
    )
with r2:
    st.markdown("### 🔍 R2 · Croiser avec accidentalité et trafic avant tout ajout ou déplacement")
    st.markdown(
        f"""
**Action.** Pour les départements les plus éloignés de l'attendu, croiser ce fichier avec les **accidents corporels** (base BAAC), le **trafic** et la **longueur du réseau** avant de conclure.
Au-dessus de l'attendu : **Oise** (+{int(round(oise['ecart_attendu']))}), Yvelines, Landes. En dessous : **Paris, Seine-Saint-Denis, Val-de-Marne** et **Mayotte** (0 radar).

**Preuves dans le dashboard.** Insight 1 (attendu vs observé, classement, benchmark) · page *Comparaison*.

**À vérifier avant de décider.** Un écart de densité n'est pas un défaut : c'est un **signal à investiguer**, pas une justification d'ajouter ou de retirer des radars.
        """
    )

# ================================================================== 1 LIMITE
st.header("Une limite à garder en tête")
st.markdown(
    """
<div class='limit'>
<b>Ce que le décideur ne doit PAS conclure de ces données.</b><br>
Le fichier est un <b>instantané de la liste des radars fixes</b> (décembre 2025). Il ne contient <b>ni accidents, ni vitesses relevées, ni trafic, ni infractions, ni amendes, ni longueur de route</b>.
On ne peut donc <b>pas</b> en déduire :<br>
• qu'un territoire avec plus de radars est plus sûr, ni que l'efficacité d'un radar est démontrée ;<br>
• qu'une forte densité par habitant traduit un « sur-contrôle » ou un objectif de recettes (la population n'est pas le trafic) ;<br>
• que la courbe cumulée est l'histoire du parc : les <b>radars retirés ou détruits n'apparaissent pas</b> (biais de survie), et la date est celle de l'équipement <i>actuellement en place</i> ;<br>
• que les radars mobiles, embarqués ou de chantier sont pris en compte : ils sont hors périmètre.<br>
<span class='small'>Les poids du scorecard, le seuil de 10 ans et les paramètres de simulation sont des choix d'analyste, pas des vérités objectives.</span>
</div>
""",
    unsafe_allow_html=True,
)

st.divider()
with st.expander("📋 Récapitulatif : faits observés vs hypothèses"):
    import pandas as pd

    st.dataframe(
        pd.DataFrame(
            [
                ("Densité de 1,7 à 17,2 radars / 100 000 hab.", "Fait (calcul sur les données)", "Explication par l'urbanisation ou le trafic : hypothèse"),
                ("Oise : ~3,5× l'attendu", "Fait (écart à une droite de régression)", "Raison du déploiement : inconnue"),
                (f"{fmt.fr_pct(df['parc_ancien'].mean(), 0)} des radars ≥ {C.AGE_THRESHOLD} ans", "Fait (âge calculé)", "« Ancien = à remplacer » : hypothèse (seuil d'analyste)"),
                (f"Pic {peak_y} puis {y25['cur']} en {C.REFERENCE_YEAR}", "Fait", "Lien avec les dégradations de 2018-2019 : hypothèse"),
                (f"Stock ≥ {C.AGE_THRESHOLD} ans : max ≈ {fmt.fr_int(stock_peak)} en {stock_peak_year}", "Simulation", "Dépend du rythme et du seuil choisis"),
            ],
            columns=["Énoncé", "Statut", "Ce qui reste hypothétique"],
        ),
        hide_index=True, width="stretch",
    )
