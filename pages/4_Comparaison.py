"""Page 4 · Comparaison & benchmark : meilleur / moins bon par rapport à quoi ? (COMPARAISON)"""
import pandas as pd
import streamlit as st

from src import charts, fmt, kpis, ui
from src import config as C

scope, df_all, ref = ui.get_scope()
ui.page_header(
    "Comparaison : mieux ou moins bien équipé, par rapport à quoi ?",
    subtitle="<b>Comparaison.</b> Un chiffre isolé ne dit rien. Quatre repères : la <b>moyenne France entière</b>, "
             "l'<b>année précédente</b>, le <b>classement</b> des territoires et le nombre de radars <b>attendu</b> compte tenu de la population.",
)
ui.scope_banner(scope)

# =============================================================== A. benchmark
st.subheader("A · Un territoire face à la France entière")
st.markdown("<span class='q'>❓ Comment ce département (ou cette région) se situe-t-il par rapport à la moyenne nationale ?</span>", unsafe_allow_html=True)

level = st.radio("Niveau de comparaison", ["Département", "Région"], horizontal=True)
nat = scope.nat
if level == "Département":
    opts = scope.stats_scope.index.tolist()
    names = scope.stats_scope["nom_dep"].to_dict()
    default = opts.index("60") if "60" in opts else 0
    pick = st.selectbox("Département", opts, index=default, format_func=lambda c: f"{c} · {names[c]}")
    sub = scope.df_slice[scope.df_slice["code_dep"] == pick]
    r = ref[ref["code_dep"] == pick].iloc[0]
    local = kpis.summary(sub, r["population"], r["superficie_km2"])
    title_loc = names[pick]
else:
    regs = sorted(scope.ref_scope["nom_region"].dropna().unique())
    pick = st.selectbox("Région", regs, index=regs.index("Île-de-France") if "Île-de-France" in regs else 0)
    sub = scope.df_slice[scope.df_slice["nom_region"] == pick]
    rr = ref[ref["nom_region"] == pick]
    local = kpis.summary(sub, rr["population"].sum(), rr["superficie_km2"].sum())
    title_loc = pick

bench = kpis.benchmark_table(local, nat)


def _fmt_row(r):
    kind = r["kind"]
    f = (lambda x: fmt.fr_pct(x, 1)) if kind == "pct" else (lambda x: fmt.fr_dec(x, 1))
    gap = (f"{fmt.fr_signed(r['Écart'] * 100, 1)} pts" if kind == "pct" else fmt.fr_signed(r["Écart"], 1))
    return pd.Series({
        "Indicateur": r["Indicateur"], "Valeur réelle": f(r["Valeur réelle"]),
        "Benchmark (France entière)": f(r["Benchmark (France entière)"]), "Écart": gap,
        "Variation (%)": fmt.fr_pct(r["Variation (%)"], 0, signed=True),
    })


# Tableau pleine largeur : les 5 colonnes exigées (valeur réelle, benchmark, écart, variation %) doivent toutes être visibles.
st.markdown(f"**{title_loc}** ({fmt.fr_int(local['n'])} radars) **vs France entière** ({fmt.fr_int(nat['n'])} radars)")
st.dataframe(bench.apply(_fmt_row, axis=1), hide_index=True, width="stretch")
st.caption("Écart = valeur réelle − benchmark ; Variation = écart ÷ benchmark. "
           "Pour les parts, l'écart est en points de pourcentage.")
st.plotly_chart(charts.benchmark_bars(bench, height=300), width="stretch", theme=None)
st.caption("Bleu : en dessous du benchmark · rouge : au-dessus. Ni l'un ni l'autre n'est « bon » ou « mauvais » en soi.")

# =============================================================== B. N vs N-1
st.divider()
st.subheader("B · Rythme de déploiement : année N vs N-1")
st.markdown("<span class='q'>❓ Le déploiement ralentit-il, et pour quels types de radars ?</span>", unsafe_allow_html=True)
yv = kpis.yoy(scope.df_scope_all_years, C.REFERENCE_YEAR)
m1, m2, m3, m4 = st.columns(4)
m1.metric(f"Mises en service {yv['year']}", fmt.fr_int(yv["cur"]), border=True)
m2.metric(f"Mises en service {yv['year'] - 1}", fmt.fr_int(yv["prev"]), border=True)
m3.metric("Écart", fmt.fr_signed(yv["diff"], 0), border=True)
m4.metric("Variation", fmt.fr_pct(yv["pct"], 0, signed=True), border=True)
st.plotly_chart(charts.yoy_bars(scope.df_scope_all_years, C.REFERENCE_YEAR), width="stretch", theme=None)
st.caption("Gris : année N-1 · bleu : année N. Les filtres de période sont ignorés ici (comparaison d'années complètes ; "
           "le fichier est daté du 30/12/2025).")

# =============================================================== C. classement
st.divider()
st.subheader("C · Classement des départements")
st.markdown("<span class='q'>❓ Quels départements sont en tête et en queue ? Lesquels sont atypiques ?</span>", unsafe_allow_html=True)
k1, k2, k3, k4 = st.columns([1.3, 1, 1, 1])
metric = k1.selectbox("Indicateur de classement", list(charts.METRICS), index=1, format_func=lambda k: charts.METRICS[k][0], key="rank_metric")
order = k2.radio("Afficher", ["Plus élevés", "Plus faibles"], horizontal=True)
topn = k3.slider("Nombre de départements", 5, 25, 10)
min_n = k4.slider("Radars minimum", 0, 30, 0, help="Écarte les départements trop petits pour que le ratio soit parlant.")

st_ = scope.stats_scope[scope.stats_scope["n"] >= min_n]
if st_.dropna(subset=[metric]).empty:
    st.info("Aucun département ne satisfait ces critères.")
else:
    bm = nat.get(metric) if metric in nat else None
    hl = [pick] if level == "Département" else None
    cc1, cc2 = st.columns([1.2, 1])
    with cc1:
        st.plotly_chart(charts.rank_bar(st_, metric, topn, ascending=(order == "Plus faibles"), highlight=hl, benchmark=bm, height=max(320, 30 * topn + 80)),
                        width="stretch", theme=None)
        if hl:
            st.caption("Le département sélectionné en A est en bleu soutenu quand il apparaît dans le classement.")
    with cc2:
        st.markdown("**Distribution et valeurs atypiques**")
        st.plotly_chart(charts.distribution_box(st_, metric), width="stretch", theme=None)
        vals = st_[metric].dropna()
        if len(vals) >= 8:
            fl = kpis.iqr_flags(vals)
            out = st_.loc[fl.index[fl["atypique"]], ["nom_dep", "n", metric]].sort_values(metric, ascending=False)
            kind = charts.METRICS[metric][1]
            if out.empty:
                st.success("Aucune valeur atypique (règle de Tukey : au-delà de 1,5 × IQR).")
            else:
                disp = out.copy()
                disp[metric] = disp[metric].map(lambda v: fmt.fr_pct(v, 1) if kind == "pct" else fmt.fr_dec(v, 1))
                disp.columns = ["Département", "Radars", charts.METRICS[metric][0]]
                st.markdown(f"**{len(out)} département(s) atypique(s)** (règle de Tukey, 1,5 × IQR) :")
                st.dataframe(disp, width="stretch")
        else:
            st.caption("Trop peu de départements dans le périmètre pour détecter des valeurs atypiques.")

# =============================================================== D. attendu vs observé
st.divider()
st.subheader("D · Nombre de radars attendu vs observé")
st.markdown("<span class='q'>❓ Quels départements ont nettement plus ou moins de radars que leur population ne le laisse prévoir ?</span>", unsafe_allow_html=True)
exp, coef = kpis.expected_vs_actual(scope.stats_nat)
hl = list(scope.stats_scope.index) if len(scope.stats_scope) < len(scope.stats_nat) else None
cs1, cs2 = st.columns([1.5, 1])
with cs1:
    st.plotly_chart(charts.scatter_expected(exp, coef, highlight=hl), width="stretch", theme=None)
    st.caption(f"Droite « attendu » : radars ≈ {coef[0] * 1e5:.2f} pour 100 000 habitants + {coef[1]:.1f} (régression linéaire sur les {len(exp)} départements). "
               "C'est un **repère statistique**, pas une norme : routes, trafic et relief ne sont pas dans les données.")
with cs2:
    over = exp.sort_values("ecart_attendu", ascending=False).head(5)
    under = exp.sort_values("ecart_attendu").head(5)

    def _t(d):
        t = d[["nom_dep", "n", "attendu", "ecart_attendu"]].copy()
        t["attendu"] = t["attendu"].round(0).astype(int)
        t["ecart_attendu"] = t["ecart_attendu"].round(0).astype(int)
        t.columns = ["Département", "Observé", "Attendu", "Écart"]
        return t

    st.markdown("**Au-dessus de l'attendu**")
    st.dataframe(_t(over), width="stretch")
    st.markdown("**En dessous de l'attendu**")
    st.dataframe(_t(under), width="stretch")
