"""Page 1 · Executive Overview : l'essentiel en un coup d'œil (HOOK → CONTEXTE → KPIs)."""
import streamlit as st

from src import charts, data, fmt, kpis, ui
from src import config as C

scope, df_all, ref = ui.get_scope()
nat, loc = scope.nat, scope.loc
ui.page_header(
    "Radars fixes en France : où en est le parc ?",
    subtitle=(
        f"<b>Pourquoi ça compte.</b> La France exploite <b>{fmt.fr_int(len(df_all))} radars automatiques fixes</b> "
        "(décembre 2025). Le parc grandit, change de technologie et vieillit : la vraie question n'est plus "
        "« combien ? » mais <b>où est-il déployé, de quand date-t-il, et où faut-il regarder en priorité ?</b>"
    ),
)

with st.expander("👤 Pour qui est ce tableau de bord, et quelles décisions permet-il ?", expanded=False):
    st.markdown(
        """
**Décideur ciblé :** le/la responsable *sécurité routière* d'une préfecture, d'un conseil départemental ou de la
Délégation à la sécurité routière (échelon national).

**Décisions éclairées :**
1. **Prioriser un audit de renouvellement** : quels départements/types concentrent les radars les plus anciens ?
2. **Cibler les analyses de couverture** : quels territoires s'écartent fortement de la moyenne nationale
   (par habitant, par km²) et méritent d'être croisés avec l'accidentalité et le trafic ?
3. **Suivre le rythme de déploiement** : le renouvellement du parc suit-il son vieillissement ?

*Ce tableau de bord éclaire où regarder ; il ne démontre pas l'efficacité des radars (voir « Decision Support »).*
        """
    )

ui.scope_banner(scope)

# ------------------------------------------------------------------ KPIs (ligne 1)
y = kpis.yoy(scope.df_scope_all_years, C.REFERENCE_YEAR)
st.subheader("Où en est-on ? Les 5 indicateurs clés")
c1, c2, c3, c4, c5 = st.columns(5)
share_nat = loc["n"] / nat["n"] if nat["n"] else float("nan")
is_nat = len(scope.stats_scope) == len(scope.stats_nat)   # périmètre = France entière : comparer à soi-même n'aurait pas de sens
REF_TXT = "Référence nationale"
c1.metric("Radars en service", fmt.fr_int(loc["n"]),
          delta=f"{fmt.fr_pct(share_nat)} du parc national" if scope.label != "France entière" else None,
          delta_color="off", border=True,
          help="Nombre de radars fixes listés au 30/12/2025 dans le périmètre et la tranche du parc sélectionnés.")
c2.metric("Radars / 100 000 hab.", fmt.fr_dec(loc["per100k"], 1),
          delta=REF_TXT if is_nat else f"{fmt.fr_signed(loc['per100k'] - nat['per100k'], 1)} vs France ({fmt.fr_dec(nat['per100k'], 1)})",
          delta_color="off", border=True,
          help="Densité rapportée à la population. Question de gestion : le territoire est-il plus ou moins équipé que la moyenne ?")
c3.metric(f"Mises en service {C.REFERENCE_YEAR}", fmt.fr_int(y["cur"]),
          delta=f"{fmt.fr_pct(y['pct'], 0, signed=True)} vs {C.REFERENCE_YEAR - 1} ({fmt.fr_int(y['prev'])})" if y["prev"] else None,
          delta_color="off", border=True,
          help="Variation annuelle (N vs N-1) : le rythme de déploiement ralentit-il ? Ignore le filtre de période.")
c4.metric("Âge moyen du parc", f"{fmt.fr_dec(loc['age_moyen'], 1)} ans",
          delta=REF_TXT if is_nat else f"{fmt.fr_signed(loc['age_moyen'] - nat['age_moyen'], 1)} an vs France ({fmt.fr_dec(nat['age_moyen'], 1)})",
          delta_color="off", border=True,
          help="Âge calculé au 31/12/2025 depuis la date de mise en service du radar actuellement en place.")
c5.metric("Radars de 10 ans et +", fmt.fr_pct(loc["part_ancien"], 0),
          delta=REF_TXT if is_nat else f"{fmt.fr_signed((loc['part_ancien'] - nat['part_ancien']) * 100, 0)} pts vs France ({fmt.fr_pct(nat['part_ancien'], 0)})",
          delta_color="off", border=True,
          help="Part du parc au-delà du seuil d'ancienneté de 10 ans (hypothèse d'analyste, pas une durée de vie technique).")

# ------------------------------------------------------------------ KPIs (ligne 2) : meilleur / moins bon / moyenne
st.markdown("")
s = scope.stats_scope.sort_values("per100k", ascending=False)
best, worst = s.iloc[0], s.iloc[-1]
second_worst = s[s["n"] > 0].iloc[-1] if (s["n"] > 0).any() else worst
c6, c7, c8, c9 = st.columns(4)
c6.metric("Département le mieux équipé", f"{best['nom_dep']}",
          delta=f"{fmt.fr_dec(best['per100k'], 1)} radars / 100 000 hab.", delta_color="off", border=True,
          help="Plus forte densité par habitant du périmètre. Attention : les petites populations amplifient les écarts.")
c7.metric("Département le moins équipé", f"{worst['nom_dep']}",
          delta=(f"{fmt.fr_dec(worst['per100k'], 1)} / 100 000 hab."
                 + (f" · hors 0 : {second_worst['nom_dep']} {fmt.fr_dec(second_worst['per100k'], 1)}" if worst["n"] == 0 else "")),
          delta_color="off", border=True,
          help="Plus faible densité par habitant du périmètre (un département sans radar est possible).")
c8.metric("Moyenne France (radars / 100 000 hab.)", f"{fmt.fr_dec(nat['per100k'], 1)}",
          delta=f"médiane des départements : {fmt.fr_dec(scope.stats_nat['per100k'].median(), 1)}", delta_color="off", border=True,
          help="Benchmark : radars de la tranche choisie / population totale des 101 départements.")
c9.metric("Radars « nouvelle génération »", fmt.fr_pct(loc["part_ng"], 0),
          delta=REF_TXT if is_nat else f"{fmt.fr_signed((loc['part_ng'] - nat['part_ng']) * 100, 0)} pts vs France ({fmt.fr_pct(nat['part_ng'], 0)})",
          delta_color="off", border=True,
          help="Part des tourelles (ETT) et radars urbains (ETU) : mesure l'avancement de la transition technologique.")

# ------------------------------------------------------------------ visuels
st.divider()
left, right = st.columns([1.15, 1])
with left:
    st.subheader("Quand le parc a-t-il été déployé ?")
    st.caption("Mises en service par année et par type de radar (parc actuel). Survolez pour le détail.")
    st.plotly_chart(charts.annual_by_type(scope.df_scope, height=400), width="stretch", theme=None)
with right:
    metro_in_scope = (scope.stats_scope["zone"] == "Métropole").any()
    st.subheader("Où ? Densité pour 100 000 habitants")
    view = "Métropole" if metro_in_scope else scope.stats_scope["nom_region"].iloc[0]
    codes = None if metro_in_scope else tuple(scope.stats_scope.index[:1])
    stats_map = scope.stats_scope if metro_in_scope else scope.stats_scope.iloc[:1]
    st.caption(f"Carte : {view}. Plus le bleu est foncé, plus la densité est élevée (échelle plafonnée au 95ᵉ centile).")
    gj = data.geojson_subset(codes)
    st.plotly_chart(
        charts.choropleth(stats_map, gj, "per100k", codes, height=400, width=400,
                          range_cap=float(scope.stats_nat["per100k"].quantile(0.95))),
        width="stretch", theme=None,
    )

st.markdown("#### Lecture rapide")
bul = [
    f"**{fmt.fr_int(loc['n'])} radars** sur « {scope.label} », soit **{fmt.fr_dec(loc['per100k'], 1)} pour 100 000 habitants**"
    + ("." if is_nat else f" ({fmt.fr_pct((loc['per100k'] / nat['per100k'] - 1), 0, signed=True)} par rapport à la France entière)."),
    f"Âge moyen **{fmt.fr_dec(loc['age_moyen'], 1)} ans** ; **{fmt.fr_pct(loc['part_ancien'], 0)}** des radars ont 10 ans ou plus.",
]
if y["prev"]:
    bul.append(f"**{y['cur']} mises en service en {y['year']}** contre {y['prev']} en {y['year'] - 1} "
               f"({fmt.fr_pct(y['pct'], 0, signed=True)}).")
for b in bul:
    st.markdown(f"- {b}")
st.page_link("pages/7_Decision_Support.py", label="→ Voir les 3 enseignements et les recommandations", icon="✅")
