"""Radars fixes en France : tableau de bord d'aide à la décision (Streamlit).

Lancement :  streamlit run app.py
Le routage (navigation) et les filtres globaux sont définis ici ; chaque page est dans pages/.
"""
import streamlit as st

from src import data, ui

st.set_page_config(
    page_title="Radars fixes en France · Aide à la décision",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)
ui.inject_css()

df = data.load_radars()
ref = data.load_ref()
ui.render_sidebar(df, ref)

pages = [
    st.Page("pages/1_Executive_Overview.py", title="Executive Overview", icon="🏠", default=True),
    st.Page("pages/2_Donnees_et_qualite.py", title="Données & qualité", icon="🧪"),
    st.Page("pages/3_Analyse.py", title="Analyse : où, quand, quoi", icon="🔎"),
    st.Page("pages/4_Comparaison.py", title="Comparaison & benchmark", icon="⚖️"),
    st.Page("pages/5_Drill_down.py", title="Drill-down & export", icon="🧭"),
    st.Page("pages/6_Scorecard_et_scenario.py", title="Scorecard & what-if", icon="🎯"),
    st.Page("pages/7_Decision_Support.py", title="Decision Support / Recommendations", icon="✅"),
]
st.navigation(pages).run()
