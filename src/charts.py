from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import config as C

FONT = "Inter, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

VMA_COLORS = {
    C.VMA_CLASSES[0]: "#84b9f3",
    C.VMA_CLASSES[1]: "#519ced",
    C.VMA_CLASSES[2]: "#2370cd",
    C.VMA_CLASSES[3]: "#0e3d7e",
    C.VMA_NA: C.NEUTRAL,
}
AGE_COLORS = {"0–4 ans": "#9dc8f7", "5–9 ans": "#519ced", "10–14 ans": "#1b64be", "15 ans et +": "#0e3d7e"}

MAP_VIEWS = {
    "Métropole": None,
    "Guadeloupe": ["971"],
    "Martinique": ["972"],
    "Guyane": ["973"],
    "La Réunion": ["974"],
    "Mayotte": ["976"],
}

METRICS = {
    "n": ("Nombre de radars", "int"),
    "per100k": ("Radars pour 100 000 habitants", "dec"),
    "per1000km2": ("Radars pour 1 000 km²", "dec"),
    "age_moyen": ("Âge moyen du parc (ans)", "dec"),
    "part_ancien": ("Part des radars de 10 ans et plus", "pct"),
    "part_ng": ("Part « nouvelle génération » (ETT+ETU)", "pct"),
}


# ------------------------------------------------------------------ style commun
def style(fig: go.Figure, height: int = 380, legend: bool = True, margin=None) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=13, color=C.INK),
        height=height,
        margin=margin or dict(l=8, r=8, t=30, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        separators=", ",
        hoverlabel=dict(bgcolor="white", font_size=13, font_family=FONT, bordercolor=C.GRID),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None, font_size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor=C.GRID, tickfont_color=C.INK_SECONDARY)
    fig.update_yaxes(gridcolor=C.GRID, zeroline=False, linecolor="rgba(0,0,0,0)", tickfont_color=C.INK_SECONDARY)
    return fig


def _fmt_axis(kind: str) -> dict:
    if kind == "pct":
        return dict(tickformat=".0%")
    if kind == "int":
        return dict(tickformat=",d")
    return dict(tickformat=",.1f")


# ------------------------------------------------------------------ temps
def annual_by_type(df: pd.DataFrame, height: int = 380) -> go.Figure:
    """Mises en service par année, empilées par type (série temporelle principale)."""
    g = df.groupby(["annee", "type_court"], observed=True).size().reset_index(name="n")
    fig = px.bar(
        g, x="annee", y="n", color="type_court",
        color_discrete_map=C.TYPE_SHORT_COLORS,
        category_orders={"type_court": [C.TYPE_SHORT[t] for t in C.TYPE_ORDER]},
        labels={"annee": "Année de mise en service", "n": "Radars mis en service", "type_court": "Type"},
    )
    fig.update_traces(marker_line_color="white", marker_line_width=1.2,
                      hovertemplate="<b>%{fullData.name}</b><br>%{x} : %{y} radars<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.18)
    tot = df.groupby("annee").size()
    if len(tot):
        y_peak = int(tot.idxmax())
        fig.add_annotation(x=y_peak, y=int(tot.max()), text=f"Pic {y_peak} : {int(tot.max())}", showarrow=True,
                           arrowhead=0, ax=38, ay=-22, font=dict(size=12, color=C.INK), arrowcolor=C.INK_SECONDARY)
        last = int(tot.index.max())
        if last != y_peak:
            fig.add_annotation(x=last, y=int(tot.loc[last]), text=f"{last} : {int(tot.loc[last])}", showarrow=True,
                               arrowhead=0, ax=0, ay=-34, font=dict(size=12, color=C.INK), arrowcolor=C.INK_SECONDARY)
    fig.update_xaxes(dtick=2)
    return style(fig, height)


def cumulative_line(df: pd.DataFrame, height: int = 300) -> go.Figure:
    """Parc actuel cumulé par année de mise en service (≠ parc historique : voir limites)."""
    g = df.groupby("annee").size().sort_index().cumsum().reset_index(name="cumul")
    fig = go.Figure(
        go.Scatter(x=g["annee"], y=g["cumul"], mode="lines+markers",
                   line=dict(color=C.ACCENT, width=2.5), marker=dict(size=7, color=C.ACCENT, line=dict(color="white", width=2)),
                   hovertemplate="%{x} : %{y:,d} radars cumulés<extra></extra>", name="Parc cumulé")
    )
    fig.update_xaxes(title="Année de mise en service", dtick=2)
    fig.update_yaxes(title="Radars cumulés (parc actuel)")
    return style(fig, height, legend=False)


def heatmap_year_type(df: pd.DataFrame, height: int = 330) -> go.Figure:
    g = df.groupby(["type_court", "annee"], observed=True).size().unstack(fill_value=0)
    g = g.reindex([C.TYPE_SHORT[t] for t in C.TYPE_ORDER]).dropna(how="all")
    g = g.reindex(columns=range(int(df["annee"].min()), int(df["annee"].max()) + 1), fill_value=0)
    fig = go.Figure(
        go.Heatmap(z=g.values, x=g.columns, y=g.index, colorscale=C.SEQUENTIAL[:6], xgap=2, ygap=2,
                   colorbar=dict(title="Radars", thickness=12),
                   hovertemplate="<b>%{y}</b><br>%{x} : %{z} radars<extra></extra>")
    )
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(dtick=2)
    return style(fig, height, legend=False)


def yoy_bars(df_all_years: pd.DataFrame, year: int = C.REFERENCE_YEAR, height: int = 320) -> go.Figure:
    """Année N vs N-1 par type : précédent en gris (contexte), courant en bleu (accent)."""
    d = df_all_years[df_all_years["annee"].isin([year - 1, year])]
    g = d.groupby(["type_court", "annee"], observed=True).size().unstack(fill_value=0)
    for y in (year - 1, year):
        if y not in g.columns:
            g[y] = 0
    order = [C.TYPE_SHORT[t] for t in C.TYPE_ORDER]
    g = g.reindex(order).fillna(0)
    fig = go.Figure()
    fig.add_bar(x=g.index, y=g[year - 1], name=str(year - 1), marker_color=C.NEUTRAL, marker_line_color="white", marker_line_width=1.2,
                hovertemplate="%{x}<br>" + str(year - 1) + " : %{y}<extra></extra>")
    fig.add_bar(x=g.index, y=g[year], name=str(year), marker_color=C.ACCENT, marker_line_color="white", marker_line_width=1.2,
                hovertemplate="%{x}<br>" + str(year) + " : %{y}<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_yaxes(title="Radars mis en service")
    return style(fig, height)


# ------------------------------------------------------------------ cartes
def choropleth(stats: pd.DataFrame, geojson_sub: dict, metric: str, view_codes, diverging_center=None,
               height: int = 520, range_cap: float | None = None, width: int = 620) -> go.Figure:
    """Carte choroplèthe par département. `diverging_center` active la palette divergente (écart au benchmark)."""
    label, kind = METRICS.get(metric, (metric, "dec"))
    d = stats.reset_index()
    if view_codes is not None:
        d = d[d["code_dep"].isin(view_codes)]
    else:  # métropole
        d = d[d["zone"] == "Métropole"]
    vals = d[metric]
    hover = (
        "<b>%{customdata[0]}</b> (%{location})<br>"
        "Radars : %{customdata[1]:,d}<br>"
        "Pour 100 000 hab. : %{customdata[2]:,.1f}<br>"
        "Pour 1 000 km² : %{customdata[3]:,.1f}<extra></extra>"
    )
    kwargs = {}
    if diverging_center is not None:
        m = float(np.nanmax(np.abs(vals - diverging_center))) or 1.0
        kwargs = dict(zmin=diverging_center - m, zmax=diverging_center + m, colorscale=C.DIVERGING)
        z = vals
    else:
        cap = range_cap if range_cap is not None else float(np.nanpercentile(vals.dropna(), 95)) if vals.notna().any() else 1.0
        kwargs = dict(zmin=0, zmax=max(cap, 1e-9), colorscale=C.SEQUENTIAL)
        z = vals
    fig = go.Figure(
        go.Choroplethmap(
            geojson=geojson_sub, locations=d["code_dep"], featureidkey="properties.code", z=z,
            customdata=np.stack([d["nom_dep"], d["n"], d["per100k"], d["per1000km2"]], axis=-1),
            hovertemplate=hover, marker_line_color="white", marker_line_width=0.6,
            colorbar=dict(title=dict(text=label, side="right"), thickness=12, len=0.8), **kwargs,
        )
    )
    # Carte vectorielle sans fond de tuiles ("white-bg") : fonctionne hors ligne, aucun appel réseau externe.
    center, zoom = _map_view(geojson_sub, list(d["code_dep"]), width=width, height=height)
    fig.update_layout(map=dict(style="white-bg", center=center, zoom=zoom))
    return style(fig, height, legend=False, margin=dict(l=0, r=0, t=6, b=0))


def _map_view(geojson_sub: dict, codes, width: int = 700, height: int = 450, pad: float = 1.08) -> tuple[dict, float]:
    """Centre et zoom d'une carte MapLibre pour cadrer les départements `codes` (emprise des contours)."""
    codes = set(codes)
    lons, lats = [], []

    def walk(c):
        if isinstance(c[0], (int, float)):
            lons.append(c[0]); lats.append(c[1])
        else:
            for x in c:
                walk(x)

    for f in geojson_sub["features"]:
        if f["properties"]["code"] in codes:
            walk(f["geometry"]["coordinates"])
    if not lons:
        return dict(lat=46.6, lon=2.5), 4.5
    lon0, lon1, lat0, lat1 = min(lons), max(lons), min(lats), max(lats)

    def merc(lat):  # ordonnée de Mercator (rad)
        return float(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))

    span_x = max(np.radians(lon1 - lon0), 1e-4) * pad
    span_y = max(merc(lat1) - merc(lat0), 1e-4) * pad
    zoom = min(np.log2(width / 512 * 2 * np.pi / span_x), np.log2(height / 512 * 2 * np.pi / span_y))
    return dict(lat=(lat0 + lat1) / 2, lon=(lon0 + lon1) / 2), float(np.clip(zoom, 1, 12))


def points_map(df: pd.DataFrame, color_by: str = "type", tiles: bool = False, geojson_sub: dict | None = None,
               height: int = 560) -> go.Figure:
    """Carte des radars (un point = un radar). Avec ou sans fond de carte OpenStreetMap."""
    if df.empty:
        return style(go.Figure(), height, legend=False)
    d = df.copy()
    d["annee_txt"] = d["annee"].astype(str)
    hover = ("<b>Radar %{customdata[0]}</b><br>%{customdata[1]}<br>Mis en service : %{customdata[2]}"
             "<br>VMA : %{customdata[3]}<br>%{customdata[4]}<extra></extra>")
    d["vma_txt"] = d["vma"].map(lambda v: "n.a." if pd.isna(v) else f"{int(v)} km/h")
    cd = ["id", "type_label", "annee_txt", "vma_txt", "nom_dep"]

    if color_by == "type":
        groups, cmap, key = [C.TYPE_SHORT[t] for t in C.TYPE_ORDER], C.TYPE_SHORT_COLORS, "type_court"
    elif color_by == "vma":
        groups, cmap, key = C.VMA_CLASSES, VMA_COLORS, "vma_classe"
    else:
        groups, cmap, key = ["0–4 ans", "5–9 ans", "10–14 ans", "15 ans et +"], AGE_COLORS, "tranche_age"

    fig = go.Figure()
    if not tiles and geojson_sub is not None:
        codes = [f["properties"]["code"] for f in geojson_sub["features"]]
        fig.add_trace(go.Choroplethmap(geojson=geojson_sub, locations=codes, featureidkey="properties.code",
                                       z=[0] * len(codes), colorscale=[[0, "#eef1f5"], [1, "#eef1f5"]],
                                       showscale=False, marker_line_color="#c9d0da", marker_line_width=0.8,
                                       hoverinfo="skip", showlegend=False))
    for g in groups:
        sub = d[d[key].astype(str) == g]
        if sub.empty:
            continue
        common = dict(name=f"{g} ({len(sub)})", customdata=sub[cd].to_numpy(), hovertemplate=hover,
                      marker=dict(size=6 if tiles else 5, color=cmap[g], opacity=0.8))
        fig.add_trace(go.Scattermap(lat=sub["lat"], lon=sub["lon"], mode="markers", **common))
    if tiles:
        # Fond OpenStreetMap/Carto : nécessite Internet (désactivable dans l'application).
        span = max(d["lon"].max() - d["lon"].min(), (d["lat"].max() - d["lat"].min()) * 1.5, 0.02)
        zoom = float(np.clip(np.log2(360 / span) - 0.2, 3, 12))
        fig.update_layout(map=dict(style="carto-positron", zoom=zoom,
                                   center=dict(lat=float(d["lat"].mean()), lon=float(d["lon"].mean()))))
    else:
        if geojson_sub is not None:
            center, zoom = _map_view(geojson_sub, [f["properties"]["code"] for f in geojson_sub["features"]], height=height)
        else:
            center, zoom = dict(lat=float(d["lat"].mean()), lon=float(d["lon"].mean())), 5.0
        fig.update_layout(map=dict(style="white-bg", center=center, zoom=zoom))
    fig = style(fig, height, margin=dict(l=0, r=0, t=0, b=0))
    fig.update_layout(legend=dict(orientation="v", x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.8)"))
    return fig


# ------------------------------------------------------------------ composition
def type_mix_bar(df: pd.DataFrame, height: int = 320) -> go.Figure:
    g = df.groupby("type_court", observed=True).size().reindex([C.TYPE_SHORT[t] for t in C.TYPE_ORDER]).dropna().reset_index(name="n")
    g["part"] = g["n"] / g["n"].sum()
    fig = px.bar(g.sort_values("n"), x="n", y="type_court", orientation="h", color="type_court",
                 color_discrete_map=C.TYPE_SHORT_COLORS, custom_data=["part"],
                 labels={"n": "Nombre de radars", "type_court": ""})
    fig.update_traces(hovertemplate="<b>%{y}</b><br>%{x:,d} radars (%{customdata[0]:.1%})<extra></extra>",
                      text=g.sort_values("n")["n"], textposition="outside", cliponaxis=False)
    fig.update_xaxes(showgrid=True, gridcolor=C.GRID)
    return style(fig, height, legend=False)


def vma_by_type(df: pd.DataFrame, height: int = 320) -> go.Figure:
    g = df.groupby(["type_court", "vma_classe"], observed=True).size().reset_index(name="n")
    g["part"] = g["n"] / g.groupby("type_court", observed=True)["n"].transform("sum")
    fig = px.bar(g, y="type_court", x="part", color="vma_classe", orientation="h",
                 color_discrete_map=VMA_COLORS, category_orders={"vma_classe": C.VMA_CLASSES, "type_court": [C.TYPE_SHORT[t] for t in C.TYPE_ORDER]},
                 custom_data=["n"], labels={"part": "Part des radars du type", "type_court": "", "vma_classe": "Classe de VMA"})
    fig.update_traces(marker_line_color="white", marker_line_width=1.2,
                      hovertemplate="<b>%{y}</b><br>%{fullData.name}<br>%{x:.0%} (%{customdata[0]} radars)<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    fig.update_yaxes(autorange="reversed")
    return style(fig, height)


def age_hist(df: pd.DataFrame, threshold: float = C.AGE_THRESHOLD, height: int = 340) -> go.Figure:
    fig = px.histogram(df, x="age_ans", color="type_court", nbins=24, color_discrete_map=C.TYPE_SHORT_COLORS,
                       category_orders={"type_court": [C.TYPE_SHORT[t] for t in C.TYPE_ORDER]},
                       labels={"age_ans": "Âge du radar (années, au 31/12/2025)", "type_court": "Type"})
    fig.update_traces(marker_line_color="white", marker_line_width=1,
                      hovertemplate="<b>%{fullData.name}</b><br>Âge ≈ %{x} ans : %{y} radars<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.04)
    fig.add_vline(x=threshold, line_dash="dash", line_color=C.INK_SECONDARY,
                  annotation_text=f"Seuil « ancien » : {threshold:g} ans", annotation_position="top right",
                  annotation_font_size=12)
    fig.update_yaxes(title="Nombre de radars")
    return style(fig, height)


def age_by_type_box(df: pd.DataFrame, height: int = 320) -> go.Figure:
    fig = px.box(df, x="type_court", y="age_ans", color="type_court", color_discrete_map=C.TYPE_SHORT_COLORS,
                 category_orders={"type_court": [C.TYPE_SHORT[t] for t in C.TYPE_ORDER]},
                 labels={"age_ans": "Âge (années)", "type_court": ""}, points=False)
    return style(fig, height, legend=False)


# ------------------------------------------------------------------ classement / distribution
def rank_bar(stats: pd.DataFrame, metric: str, n: int = 10, ascending: bool = False, highlight=None,
             benchmark: float | None = None, height: int = 420) -> go.Figure:
    label, kind = METRICS[metric]
    d = stats.dropna(subset=[metric]).sort_values(metric, ascending=ascending).head(n).iloc[::-1]
    colors = [C.ACCENT if (highlight and c in highlight) else "#9dc8f7" for c in d.index]
    fmt = {"pct": ".1%", "int": ",d", "dec": ",.1f"}[kind]
    fig = go.Figure(
        go.Bar(x=d[metric], y=d["nom_dep"] + " (" + d.index + ")", orientation="h", marker_color=colors,
               marker_line_color="white", marker_line_width=1.2,
               customdata=np.stack([d["n"], d["population"]], axis=-1),
               hovertemplate=f"<b>%{{y}}</b><br>{label} : %{{x:{fmt}}}<br>Radars : %{{customdata[0]:,d}} · Population : %{{customdata[1]:,d}}<extra></extra>")
    )
    if benchmark is not None and np.isfinite(benchmark):
        fig.add_vline(x=benchmark, line_dash="dash", line_color=C.INK,
                      annotation_text=f"France entière : {benchmark:.1%}" if kind == "pct" else f"France entière : {benchmark:,.1f}".replace(".", ","),
                      annotation_position="bottom right", annotation_font_size=12)
    fig.update_xaxes(title=label, showgrid=True, gridcolor=C.GRID, **_fmt_axis(kind))
    return style(fig, height, legend=False)


def distribution_box(stats: pd.DataFrame, metric: str, height: int = 300) -> go.Figure:
    label, kind = METRICS[metric]
    d = stats.dropna(subset=[metric]).copy()
    fig = px.box(d, x=metric, points="all", hover_name="nom_dep",
                 hover_data={"n": True, metric: ":.2f"}, labels={metric: label, "n": "Radars"})
    fig.update_traces(marker=dict(color=C.ACCENT, size=6, opacity=0.65, line=dict(color="white", width=1)),
                      line_color=C.INK_SECONDARY, fillcolor="rgba(37,125,224,0.12)", boxmean=True, jitter=0.4)
    fig.update_xaxes(showgrid=True, gridcolor=C.GRID, **_fmt_axis(kind))
    fig.update_yaxes(showticklabels=False)
    return style(fig, height, legend=False)


def scatter_expected(s: pd.DataFrame, coef: tuple, highlight=None, height: int = 460, label_n: int = 6) -> go.Figure:
    """Population vs nombre de radars + droite « attendu ». Les plus gros écarts sont étiquetés."""
    a, b = coef
    fig = go.Figure()
    xs = np.linspace(0, s["population"].max() * 1.03, 50)
    fig.add_trace(go.Scatter(x=xs, y=a * xs + b, mode="lines", name="Nombre « attendu » (selon la population)",
                             line=dict(color=C.INK_SECONDARY, dash="dash", width=1.6), hoverinfo="skip"))
    hl = set(highlight or [])
    colors = [C.ACCENT if c in hl else "#9dc8f7" for c in s.index]
    sizes = [11 if c in hl else 8 for c in s.index]
    fig.add_trace(go.Scatter(
        x=s["population"], y=s["n"], mode="markers", name="Départements",
        marker=dict(color=colors, size=sizes, line=dict(color="white", width=1.5)),
        customdata=np.stack([s["nom_dep"], s["attendu"], s["ecart_attendu"], s["ratio_attendu"].fillna(0)], axis=-1),
        hovertemplate="<b>%{customdata[0]}</b><br>Population : %{x:,d}<br>Radars : %{y}<br>Attendu : %{customdata[1]:.0f}"
                      "<br>Écart : %{customdata[2]:+.0f} (×%{customdata[3]:.1f})<extra></extra>"))
    top = s.reindex(s["ecart_attendu"].abs().sort_values(ascending=False).index).head(label_n)
    for code, r in top.iterrows():
        fig.add_annotation(x=r["population"], y=r["n"], text=r["nom_dep"], showarrow=False, yshift=12,
                           font=dict(size=11, color=C.INK))
    fig.update_xaxes(title="Population du département", tickformat=",d")
    fig.update_yaxes(title="Nombre de radars")
    return style(fig, height)


def region_bars(reg: pd.DataFrame, national: float, height: int = 460) -> go.Figure:
    """Densité par région (radars / 100 000 hab.) avec repère national."""
    d = reg.sort_values("per100k")
    colors = [C.ACCENT if v >= national else "#9dc8f7" for v in d["per100k"]]
    fig = go.Figure(go.Bar(x=d["per100k"], y=d.index, orientation="h", marker_color=colors, marker_line_color="white",
                           marker_line_width=1.2, customdata=np.stack([d["n"], d["population"]], axis=-1),
                           hovertemplate="<b>%{y}</b><br>%{x:.1f} radars / 100 000 hab.<br>%{customdata[0]:,d} radars · %{customdata[1]:,d} hab.<extra></extra>"))
    fig.add_vline(x=national, line_dash="dash", line_color=C.INK,
                  annotation_text=f"France : {national:.1f}".replace(".", ","), annotation_position="bottom right", annotation_font_size=12)
    fig.update_xaxes(title="Radars pour 100 000 habitants", showgrid=True, gridcolor=C.GRID)
    return style(fig, height, legend=False)


def benchmark_bars(bench: pd.DataFrame, height: int = 320) -> go.Figure:
    """Variation relative (%) de chaque indicateur par rapport au benchmark (divergent : bleu < 0 < rouge)."""
    d = bench.dropna(subset=["Variation (%)"]).iloc[::-1]
    colors = [C.DIVERGING[4] if v > 0 else C.DIVERGING[0] for v in d["Variation (%)"]]
    fig = go.Figure(go.Bar(x=d["Variation (%)"], y=d["Indicateur"], orientation="h", marker_color=colors,
                           marker_line_color="white", marker_line_width=1.2,
                           hovertemplate="<b>%{y}</b><br>%{x:+.0%} vs France entière<extra></extra>",
                           text=[f"{v:+.0%}".replace(".", ",") for v in d["Variation (%)"]], textposition="outside", cliponaxis=False))
    fig.add_vline(x=0, line_color=C.INK, line_width=1)
    vmin, vmax = float(d["Variation (%)"].min()), float(d["Variation (%)"].max())
    pad = 0.35 * max(abs(vmin), abs(vmax), 0.1)          # marge pour que les étiquettes ne chevauchent ni l'axe ni les libellés
    fig.update_xaxes(tickformat="+.0%", showgrid=True, gridcolor=C.GRID, title="Écart relatif au benchmark",
                     range=[min(vmin, 0) - pad, max(vmax, 0) + pad])
    fig.update_yaxes(automargin=True)
    return style(fig, height, legend=False)


def treemap(df: pd.DataFrame, height: int = 560) -> go.Figure:
    """Drill-down hiérarchique : région → département → type de radar (cliquer pour descendre)."""
    g = df.groupby(["nom_region", "nom_dep", "type_court"], observed=True).size().reset_index(name="n")
    # px.treemap complète les valeurs manquantes de la hiérarchie : impossible sur une colonne catégorielle.
    g = g.astype({"nom_region": str, "nom_dep": str, "type_court": str})
    cmap = dict(C.TYPE_SHORT_COLORS)
    cmap["(?)"] = "#e7eaef"
    fig = px.treemap(g, path=[px.Constant("France"), "nom_region", "nom_dep", "type_court"], values="n",
                     color="type_court", color_discrete_map=cmap, maxdepth=3)
    fig.update_traces(root_color="#e7eaef", marker_line_width=1.5, marker_line_color="white",
                      hovertemplate="<b>%{label}</b><br>%{value:,d} radars<extra></extra>", textinfo="label+value")
    return style(fig, height, legend=False, margin=dict(l=0, r=0, t=6, b=0))


# ------------------------------------------------------------------ scorecard et simulation
def scorecard_bars(sc: pd.DataFrame, top: int = 15, height: int = 520) -> go.Figure:
    d = sc.head(top).iloc[::-1]
    names = d["nom_dep"] + " (" + d.index + ")"
    fig = go.Figure()
    parts = [("w_anciennete", "Ancienneté du parc", C.CATEGORICAL[0]),
             ("w_couverture", "Faible couverture (radars/100 000 hab.)", C.CATEGORICAL[1]),
             ("w_renouvellement", "Faible renouvellement récent", C.CATEGORICAL[2])]
    for col, name, color in parts:
        fig.add_bar(x=d[col], y=names, orientation="h", name=name, marker_color=color,
                    marker_line_color="white", marker_line_width=1.5,
                    hovertemplate="<b>%{y}</b><br>" + name + " : %{x:.1f} pts<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="Score de priorité d'examen (0–100)", showgrid=True, gridcolor=C.GRID)
    return style(fig, height)


def projection_lines(proj: pd.DataFrame, threshold: float, height: int = 360) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=proj["annee"], y=proj["Sans remplacement"], mode="lines", name="Sans remplacement",
                             line=dict(color=C.NEUTRAL, width=2.5, dash="dot"),
                             hovertemplate="%{x} : %{y:,d} radars ≥ seuil<extra>Sans remplacement</extra>"))
    fig.add_trace(go.Scatter(x=proj["annee"], y=proj["Avec remplacement"], mode="lines+markers", name="Avec remplacement (simulation)",
                             line=dict(color=C.ACCENT, width=2.5), marker=dict(size=6, line=dict(color="white", width=1.5)),
                             hovertemplate="%{x} : %{y:,d} radars ≥ seuil<extra>Avec remplacement</extra>"))
    fig.update_xaxes(title="Année (projection)", dtick=2)
    fig.update_yaxes(title=f"Radars ayant ≥ {threshold:g} ans")
    return style(fig, height)
