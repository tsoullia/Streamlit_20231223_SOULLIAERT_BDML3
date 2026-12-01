"""Page 3 · Analyse : où, quand, de quoi est fait le parc ? (ANALYSE)"""
import streamlit as st

from src import charts, data, fmt, kpis, ui
from src import config as C

scope, df_all, ref = ui.get_scope()
d = scope.df_scope
ui.page_header(
    "Analyse : où, quand, de quoi est fait le parc ?",
    subtitle="<b>Analyse.</b> Trois questions pour comprendre la structure du parc : sa <b>géographie</b>, son <b>histoire</b> "
             "et sa <b>composition</b> technique. Chaque onglet répond à une question de gestion.",
)
ui.scope_banner(scope)

tab_where, tab_when, tab_what = st.tabs(["📍 Où ?", "📅 Quand ?", "🧩 De quoi est-il fait ?"])

# ------------------------------------------------------------------ OÙ
with tab_where:
    st.markdown("<span class='q'>❓ Où le parc est-il concentré, et où est-il plus dense que la moyenne ?</span>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.2, 1, 1])
    mode = c1.radio("Représentation", ["Densité par département", "Radars individuels"], horizontal=True)
    view = c2.selectbox("Zone affichée", list(charts.MAP_VIEWS), help="Les DOM sont affichés séparément pour garder une carte lisible.")
    codes = charts.MAP_VIEWS[view]
    gj = data.geojson_subset(tuple(codes) if codes else None)

    if mode == "Densité par département":
        metric = c3.selectbox("Indicateur", list(charts.METRICS), index=1, format_func=lambda k: charts.METRICS[k][0])
        compare = st.toggle("Afficher l'écart à la moyenne France entière (palette divergente)", value=False,
                            help="Bleu = en dessous de la moyenne, rouge = au-dessus, gris = proche de la moyenne.")
        stats = scope.stats_scope
        if stats.empty:
            st.info("Aucun département dans ce périmètre.")
        else:
            center = scope.nat.get(metric if metric != "n" else "per100k") if compare else None
            if compare and metric == "n":
                st.info("L'écart à la moyenne n'a de sens que pour un indicateur rapporté (densité, âge, part).")
                center = None
            fig = charts.choropleth(stats, gj, metric, codes, diverging_center=center, height=560,
                                    range_cap=float(scope.stats_nat[metric].quantile(0.95)) if not compare else None)
            st.plotly_chart(fig, width="stretch", theme=None)
    else:
        color_by = c3.selectbox("Colorer par", ["type", "vma", "age"],
                                format_func={"type": "Type de radar", "vma": "Classe de VMA", "age": "Tranche d'âge"}.get)
        tiles = st.toggle("Fond de carte OpenStreetMap (nécessite Internet)", value=False)
        sub = d[d["zone"] == "Métropole"] if codes is None else d[d["code_dep"].isin(codes)]
        if sub.empty:
            st.info("Aucun radar à afficher pour cette zone avec les filtres actuels.")
        else:
            st.plotly_chart(charts.points_map(sub, color_by, tiles, gj, height=600), width="stretch", theme=None)
            st.caption(f"{fmt.fr_int(len(sub))} radars affichés. Cliquez sur la légende pour masquer/isoler une catégorie.")

    st.markdown("##### Densité par région")
    rs = kpis.region_stats(scope.stats_scope)
    rs = rs[rs["population"] > 0]
    st.plotly_chart(charts.region_bars(rs, scope.nat["per100k"], height=max(260, 28 * len(rs) + 90)), width="stretch", theme=None)
    st.caption("Bleu foncé : région au-dessus de la moyenne France entière (ligne pointillée) ; bleu clair : en dessous.")

# ------------------------------------------------------------------ QUAND
with tab_when:
    st.markdown("<span class='q'>❓ Comment le déploiement a-t-il évolué, et quand les technologies se sont-elles succédé ?</span>", unsafe_allow_html=True)
    st.plotly_chart(charts.annual_by_type(d, 400), width="stretch", theme=None)
    yc = kpis.yearly_counts(d)
    if len(yc):
        recent = yc[yc.index >= C.REFERENCE_YEAR - 2].sum()
        st.markdown(
            f"**Lecture.** Pic en **{int(yc.idxmax())}** ({int(yc.max())} radars) ; "
            f"**{fmt.fr_pct(recent / yc.sum(), 0)}** du parc du périmètre a été mis en service sur les 3 dernières années. "
            f"Les ETF « classiques » dominent avant 2012, les ETT « tourelles » à partir de 2019."
        )
    cA, cB = st.columns([1.1, 1])
    with cA:
        st.markdown("##### Type × année (carte de chaleur)")
        st.plotly_chart(charts.heatmap_year_type(d), width="stretch", theme=None)
    with cB:
        st.markdown("##### Parc actuel cumulé")
        st.plotly_chart(charts.cumulative_line(d), width="stretch", theme=None)
        st.caption("⚠️ Courbe du **parc actuel** par année de mise en service, pas du parc historique : "
                   "les radars retirés ou détruits ne figurent pas dans le fichier.")

# ------------------------------------------------------------------ QUOI
with tab_what:
    st.markdown("<span class='q'>❓ Quels types de radars et quelles vitesses contrôle-t-on ? Quel est leur âge ?</span>", unsafe_allow_html=True)
    cA, cB = st.columns(2)
    with cA:
        st.markdown("##### Répartition par type")
        st.plotly_chart(charts.type_mix_bar(d), width="stretch", theme=None)
    with cB:
        st.markdown("##### VMA contrôlée selon le type")
        st.plotly_chart(charts.vma_by_type(d), width="stretch", theme=None)
        st.caption("VMA = vitesse maximale autorisée au point de contrôle (≠ vitesse réellement constatée).")
    st.markdown("##### Âge du parc, par type")
    st.plotly_chart(charts.age_hist(d, C.AGE_THRESHOLD), width="stretch", theme=None)
    old = d[d["parc_ancien"]]
    if len(old):
        top = old["type_court"].value_counts()
        st.markdown(
            f"**Lecture.** {fmt.fr_int(len(old))} radars ({fmt.fr_pct(len(old) / len(d), 0)}) ont ≥ {C.AGE_THRESHOLD} ans ; "
            f"ils sont principalement de type **{top.index[0]}** ({fmt.fr_int(top.iloc[0])}). "
            "Les ETT et ETU, récents par construction, ne dépassent jamais ce seuil."
        )
