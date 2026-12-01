"""Page 6 · Scorecard composite (poids réglables) et simulation de renouvellement (what-if)."""
import pandas as pd
import streamlit as st

from src import charts, fmt, kpis, ui
from src import config as C

scope, df_all, ref = ui.get_scope()
ui.page_header(
    "Scorecard et scénario : où examiner en priorité ?",
    subtitle="<b>Outils d'aide à la priorisation.</b> Un <b>score composite</b> classe les départements à examiner en premier, "
             "et une <b>simulation</b> montre ce que donnerait un rythme de remplacement donné. "
             "<b>Les poids et les hypothèses sont des choix d'analyste, réglables : ils ne sont pas objectifs.</b>",
)
ui.scope_banner(scope)
st.caption("ℹ️ Cette page ignore le filtre de période (le score a besoin de tout l'historique), mais respecte territoire, type et VMA.")

df_sc = scope.df_scope_all_years
ref_sc = scope.ref_scope

# =============================================================== A. scorecard
st.subheader("A · Score de priorité d'examen par département")
st.markdown("<span class='q'>❓ Quels départements cumulent un parc ancien, une faible couverture et peu de renouvellement récent ?</span>", unsafe_allow_html=True)

cw, cp = st.columns([1.1, 1])
with cw:
    st.markdown("**Poids des composantes** (normalisés automatiquement pour totaliser 100 %)")
    w1 = st.slider("Ancienneté du parc : part des radars ≥ seuil", 0, 100, 40, key="w_anc")
    w2 = st.slider("Faible couverture : 1 − densité (radars / 100 000 hab.)", 0, 100, 30, key="w_cov")
    w3 = st.slider("Faible renouvellement récent : 1 − part des radars de 2023-2025", 0, 100, 30, key="w_ren")
with cp:
    thr = st.slider("Seuil « radar ancien » (années) : hypothèse", 5, 20, C.AGE_THRESHOLD, key="sc_thr",
                    help="La durée de vie technique d'un radar n'est pas dans les données : ce seuil est un choix.")
    min_n = st.slider("Radars minimum par département", 1, 40, 10, key="sc_min",
                      help="Les ratios sont instables sur de petits effectifs ; les départements en dessous sont exclus du score.")
    topn = st.slider("Nombre de départements affichés", 5, 25, 12, key="sc_top")

weights = {"anciennete": w1, "couverture": w2, "renouvellement": w3}
if w1 + w2 + w3 == 0:
    st.warning("Au moins un poids doit être supérieur à zéro.")
    st.stop()
sc = kpis.scorecard(df_sc, ref_sc, weights, thr, min_n)
if sc.empty or len(sc) < 2:
    st.info("Pas assez de départements avec suffisamment de radars dans ce périmètre pour calculer un score. Élargissez le territoire ou baissez le minimum.")
else:
    tot = w1 + w2 + w3
    st.latex(
        rf"\text{{Score}} = 100 \times \left( {w1 / tot:.2f}\,A + {w2 / tot:.2f}\,C + {w3 / tot:.2f}\,R \right)"
    )
    st.caption("A = ancienneté, C = faible couverture, R = faible renouvellement récent. Chaque composante est ramenée entre 0 (le plus favorable) "
               f"et 1 (le plus à examiner) par normalisation min-max sur les {len(sc)} départements retenus : le score est donc **relatif au périmètre**, pas absolu.")

    cc1, cc2 = st.columns([1.25, 1])
    with cc1:
        st.plotly_chart(charts.scorecard_bars(sc, topn), width="stretch", theme=None)
    with cc2:
        t = sc.head(topn).reset_index()
        t.insert(0, "Rang", range(1, len(t) + 1))
        t = t[["Rang", "nom_dep", "n", "part_ancien", "per100k", "part_recent", "score"]]
        t.columns = ["Rang", "Département", "Radars", f"Part ≥ {thr} ans", "Radars / 100k hab.", "Part 2023-25", "Score"]
        st.dataframe(
            t, hide_index=True, width="stretch", height=min(560, 38 * len(t) + 40),
            column_config={
                f"Part ≥ {thr} ans": st.column_config.NumberColumn(format="percent"),
                "Part 2023-25": st.column_config.NumberColumn(format="percent"),
                "Radars / 100k hab.": st.column_config.NumberColumn(format="%.1f"),
                "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
            },
        )
    st.download_button("⬇️ Exporter le scorecard (CSV)", sc.reset_index().to_csv(index=False).encode("utf-8-sig"),
                       file_name="scorecard_departements.csv", mime="text/csv")

    # --- robustesse : le classement dépend-il des poids ?
    with st.expander("🧪 Ce classement est-il robuste aux poids choisis ?", expanded=True):
        presets = {"Ancienneté d'abord (70/15/15)": (70, 15, 15), "Équilibré (34/33/33)": (34, 33, 33),
                   "Couverture d'abord (15/70/15)": (15, 70, 15)}
        ranks = {}
        for name, (a, b, c) in presets.items():
            s2 = kpis.scorecard(df_sc, ref_sc, {"anciennete": a, "couverture": b, "renouvellement": c}, thr, min_n)
            ranks[name] = pd.Series(range(1, len(s2) + 1), index=s2.index)
        rk = pd.DataFrame(ranks)
        top_any = rk[(rk <= 10).any(axis=1)].copy()
        top_any["Dans le top 10 sous N jeux de poids"] = (top_any <= 10).sum(axis=1)
        top_any.insert(0, "Département", sc.loc[top_any.index, "nom_dep"])
        top_any = top_any.sort_values(["Dans le top 10 sous N jeux de poids"] + list(presets), ascending=[False] + [True] * len(presets))
        st.dataframe(top_any, width="stretch", height=min(420, 38 * len(top_any) + 40))
        robust = top_any[top_any["Dans le top 10 sous N jeux de poids"] == len(presets)]
        if len(robust):
            st.success(f"**{len(robust)} département(s) restent dans le top 10 sous les 3 jeux de poids** : "
                       + ", ".join(robust["Département"]) + ". Ce sont les signaux les plus solides.")
        else:
            st.info("Aucun département n'est dans le top 10 sous les 3 jeux de poids : le classement dépend fortement des poids choisis. À interpréter avec prudence.")

# =============================================================== B. what-if
st.divider()
st.subheader("B · Simulation : à quel rythme faut-il remplacer les radars anciens ?")
st.markdown("<span class='q'>❓ Si l'on remplace N radars anciens par an, le stock de radars ≥ seuil diminue-t-il ?</span>", unsafe_allow_html=True)
st.warning("**Simulation, pas un résultat observé.** Hypothèses : remplacement 1 pour 1, des plus anciens d'abord ; aucun radar ajouté ou retiré par ailleurs ; "
           "un radar neuf ne franchit pas le seuil sur l'horizon ; le seuil d'ancienneté est un choix, pas une durée de vie technique.", icon="⚠️")

yv = kpis.yoy(df_sc, C.REFERENCE_YEAR)
cs1, cs2, cs3 = st.columns(3)
thr2 = cs1.slider("Seuil d'ancienneté (années)", 5, 20, thr, key="wi_thr")
default_pace = max(int(yv["cur"]), 1)
pace = cs2.number_input("Remplacements par an (radars)", min_value=0, max_value=2000, value=default_pace, step=5,
                        key=f"wi_pace_{scope.label}_{len(df_sc)}",
                        help=f"Valeur par défaut = mises en service {C.REFERENCE_YEAR} du périmètre ({default_pace}), "
                             "qui comprennent aussi d'éventuelles créations : c'est donc une borne haute du remplacement.")
horizon = cs3.slider("Horizon (années)", 5, 25, 15, key="wi_h")

proj = kpis.renewal_projection(df_sc, thr2, float(pace), horizon)
stock0 = int(proj["Sans remplacement"].iloc[0])
zero = kpis.first_zero_year(proj)
peak = proj["Avec remplacement"].max()
peak_year = int(proj.loc[proj["Avec remplacement"].idxmax(), "annee"])
end_val = int(proj["Avec remplacement"].iloc[-1])
m1, m2, m3, m4 = st.columns(4)
m1.metric(f"Radars ≥ {thr2} ans aujourd'hui", fmt.fr_int(stock0), delta="observé", delta_color="off", border=True)
m2.metric("Années pour tout remplacer (stock actuel seul)", fmt.fr_dec(stock0 / pace, 1) if pace else "∞", delta="calcul simple, sans vieillissement du reste", delta_color="off", border=True)
m3.metric(f"Stock maximal projeté (simulation)", fmt.fr_int(peak), delta=f"en {peak_year}" if peak > stock0 else "dès aujourd'hui", delta_color="off", border=True)
m4.metric("Stock à l'horizon (simulation)", fmt.fr_int(end_val),
          delta=f"extinction en {zero}" if zero else f"pas d'extinction avant {C.REFERENCE_YEAR + horizon}", delta_color="off", border=True)
st.plotly_chart(charts.projection_lines(proj, thr2), width="stretch", theme=None)
st.markdown(
    "**Lecture.** La courbe grise montre ce qui se passe **sans rien faire** : le stock de radars anciens continue d'augmenter "
    "car les cohortes déployées à partir de 2019 franchissent le seuil à leur tour. Comparez avec la courbe bleue pour estimer l'effort de remplacement "
    "nécessaire pour inverser la tendance. *Ordre de grandeur uniquement.*"
)
