"""Page 5 · Drill-down & export : France → Région → Département → radar (exploration détaillée)."""
import pandas as pd
import streamlit as st

from src import charts, data, fmt, ui
from src import config as C

scope, df_all, ref = ui.get_scope()
d = scope.df_scope
ui.page_header(
    "Drill-down : descendre jusqu'au radar",
    subtitle="<b>Exploration.</b> Naviguez de la France entière jusqu'au radar individuel : arborescence cliquable, "
             "fiche d'un département, table triable et export des données filtrées.",
    questions=["Comment se répartit le parc région par région, département par département ?", "Quel est le profil d'un département précis ?"],
)
ui.scope_banner(scope)

tab_tree, tab_dep, tab_table = st.tabs(["🌳 Arborescence", "🏛️ Fiche département", "📋 Table & export"])

# ------------------------------------------------------------------ arborescence
with tab_tree:
    st.markdown("Cliquez sur une région pour zoomer sur ses départements, puis sur un département pour voir ses types de radars. "
                "Cliquez sur la barre supérieure pour remonter.")
    st.plotly_chart(charts.treemap(d), width="stretch", theme=None)
    st.caption("Surface = nombre de radars ; couleur des feuilles = type de radar (mêmes couleurs que partout).")

# ------------------------------------------------------------------ fiche département
with tab_dep:
    deps = scope.stats_scope[scope.stats_scope["n"] > 0]
    if deps.empty:
        st.info("Aucun département avec radar dans le périmètre.")
    else:
        names = deps["nom_dep"].to_dict()
        order = sorted(deps.index)
        default = order.index("60") if "60" in order else 0
        code = st.selectbox("Département", order, index=default, format_func=lambda c: f"{c} · {names[c]}", key="dd_dep")
        row = scope.stats_nat.loc[code]
        sub = scope.df_slice[scope.df_slice["code_dep"] == code]
        st.markdown(f"### {row['nom_dep']} · {row['nom_region']}")
        a, b, c, e = st.columns(4)
        a.metric("Radars", fmt.fr_int(row["n"]), border=True)
        b.metric("Pour 100 000 hab.", fmt.fr_dec(row["per100k"], 1),
                 delta=f"{fmt.fr_signed(row['per100k'] - scope.nat['per100k'], 1)} vs France", delta_color="off", border=True)
        c.metric("Âge moyen", f"{fmt.fr_dec(row['age_moyen'], 1)} ans",
                 delta=f"{fmt.fr_signed(row['age_moyen'] - scope.nat['age_moyen'], 1)} vs France", delta_color="off", border=True)
        e.metric("Radars de 10 ans et +", fmt.fr_pct(row["part_ancien"], 0),
                 delta=f"{fmt.fr_signed((row['part_ancien'] - scope.nat['part_ancien']) * 100, 0)} pts vs France", delta_color="off", border=True)

        m1, m2 = st.columns([1.3, 1])
        with m1:
            tiles = st.toggle("Fond de carte OpenStreetMap (nécessite Internet)", value=False, key="dd_tiles")
            color_by = st.radio("Colorer par", ["type", "vma", "age"], horizontal=True,
                                format_func={"type": "Type", "vma": "VMA", "age": "Âge"}.get, key="dd_color")
            st.plotly_chart(charts.points_map(sub, color_by, tiles, data.geojson_subset((code,)), height=480), width="stretch", theme=None)
        with m2:
            st.markdown("**Mix de types : département vs France**")
            mix = pd.concat(
                [sub["type_court"].value_counts(normalize=True).rename(row["nom_dep"]),
                 scope.df_slice["type_court"].value_counts(normalize=True).rename("France entière")], axis=1,
            ).fillna(0).reindex([C.TYPE_SHORT[t] for t in C.TYPE_ORDER])
            import plotly.graph_objects as go
            fig = go.Figure()
            fig.add_bar(x=mix.index, y=mix["France entière"], name="France entière", marker_color=C.NEUTRAL,
                        marker_line_color="white", marker_line_width=1.2,
                        hovertemplate="%{x}<br>France : %{y:.0%}<extra></extra>")
            fig.add_bar(x=mix.index, y=mix[row["nom_dep"]], name=row["nom_dep"], marker_color=C.ACCENT,
                        marker_line_color="white", marker_line_width=1.2,
                        hovertemplate="%{x}<br>" + row["nom_dep"] + " : %{y:.0%}<extra></extra>")
            fig.update_layout(barmode="group", bargap=0.2)
            fig.update_yaxes(tickformat=".0%", title="Part des radars")
            fig.update_xaxes(tickangle=-30)
            st.plotly_chart(charts.style(fig, 300), width="stretch", theme=None)
            st.markdown("**Mises en service par année**")
            st.plotly_chart(charts.annual_by_type(sub, 300), width="stretch", theme=None)

# ------------------------------------------------------------------ table & export
with tab_table:
    st.markdown("<span class='q'>❓ Quels sont précisément les radars concernés par mes filtres ?</span>", unsafe_allow_html=True)
    q = st.text_input("🔎 Rechercher (numéro de radar, département, région, type…)", "")
    t = d.copy()
    t["date_mise_service"] = t["date_mise_service"].dt.date
    if q.strip():
        needle = q.strip().lower()
        hay = (t["id"].astype(str) + " " + t["nom_dep"].astype(str) + " " + t["nom_region"].astype(str) + " " + t["type"].astype(str)).str.lower()
        t = t[hay.str.contains(needle, regex=False)]
    show_cols = ["id", "type", "date_mise_service", "age_ans", "vma", "vma_classe", "nom_dep", "code_dep", "nom_region", "lat", "lon"]
    st.dataframe(
        t[show_cols], hide_index=True, width="stretch", height=430,
        column_config={
            "id": "Numéro", "type": "Type", "date_mise_service": st.column_config.DateColumn("Mise en service", format="DD/MM/YYYY"),
            "age_ans": st.column_config.ProgressColumn("Âge (ans)", min_value=0, max_value=23, format="%.1f"),
            "vma": st.column_config.NumberColumn("VMA (km/h)", format="%d"),
            "vma_classe": "Classe VMA", "nom_dep": "Département", "code_dep": "Code", "nom_region": "Région",
            "lat": st.column_config.NumberColumn("Latitude", format="%.4f"), "lon": st.column_config.NumberColumn("Longitude", format="%.4f"),
        },
    )
    st.caption(f"{fmt.fr_int(len(t))} radars affichés sur {fmt.fr_int(len(d))} dans le périmètre. Cliquez sur un en-tête pour trier.")

    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Radars filtrés (CSV)", t.to_csv(index=False).encode("utf-8-sig"),
                       file_name="radars_filtres.csv", mime="text/csv", width="stretch")
    stats_export = scope.stats_scope.reset_index()
    c2.download_button("⬇️ Statistiques par département (CSV)", stats_export.to_csv(index=False).encode("utf-8-sig"),
                       file_name="departements_stats.csv", mime="text/csv", width="stretch")
    c3.download_button("⬇️ Jeu complet nettoyé (CSV)", df_all.to_csv(index=False).encode("utf-8-sig"),
                       file_name="radars_clean.csv", mime="text/csv", width="stretch")
