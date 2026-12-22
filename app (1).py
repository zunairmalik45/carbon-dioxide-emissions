import math
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ------------------------------------------------------------
# CO2 EMISSIONS EXPLORER
# Research question:
# Who is really responsible for climate change, and is anyone
# actually reducing their emissions?
#
# HOW THE VIEWS ARE CONNECTED
# Two shared filters control every chart: a year and a country.
#   - The sidebar sets either of them.
#   - Clicking a country in any chart sets the country filter.
#     Clicking the same country again clears it.
#   - Clicking a point in the trend chart sets the year filter.
# Orange always means "the selected country".
# ------------------------------------------------------------

st.set_page_config(page_title="CO2 Emissions Explorer", page_icon="🌍", layout="wide")

BLUE_DARK = "#174A7E"
BLUE_MEDIUM = "#3979B9"
BLUE_LIGHT = "#2A9D8F"
HIGHLIGHT = "#E4572E"   # selected country, in every chart
NO_DATA = "#C9C9C9"     # map areas without a value
GROUP_COLOURS = {"High": BLUE_DARK, "Medium": BLUE_MEDIUM, "Low": BLUE_LIGHT}
FUEL_COLOURS = {"Coal": BLUE_DARK, "Oil": BLUE_MEDIUM, "Gas": BLUE_LIGHT}
FUEL_NAMES = {"coal_co2": "Coal", "oil_co2": "Oil", "gas_co2": "Gas"}
ALL = "All countries"
BASE_YEAR = 1990
LAST_YEAR = 2023
COLUMNS = ["country", "year", "iso_code", "population", "gdp", "co2", "co2_per_capita",
           "coal_co2", "oil_co2", "gas_co2"]
DATA_DIR = Path(__file__).parent / "data"


# ------------------------------------------------------------
# Data
# ------------------------------------------------------------
@st.cache_data
def load_data():
    # Read only what the charts use: this keeps the app fast and light on memory.
    frames = []
    for file_name in ("co2_cleaned.csv", "owid-co2-data.csv"):
        frame = pd.read_csv(DATA_DIR / file_name, usecols=lambda c: c in COLUMNS)
        frame["year"] = pd.to_numeric(frame["year"], errors="coerce")
        frame = frame[frame["year"].between(BASE_YEAR, LAST_YEAR)].copy()
        frame["year"] = frame["year"].astype(int)
        frames.append(frame)
    return frames[0], frames[1]


try:
    data, original = load_data()
except Exception as exc:
    st.error("The dashboard could not load its data files.")
    st.write("Check that both CSV files are inside the app's `data` folder.")
    st.exception(exc)
    st.stop()

countries = sorted(data["country"].dropna().unique())
min_year = max(BASE_YEAR, int(data["year"].min()))
max_year = min(LAST_YEAR, int(data["year"].max()))


# ------------------------------------------------------------
# Shared filters and click handling
# ------------------------------------------------------------
st.session_state.setdefault("year", max_year)
st.session_state.setdefault("country", ALL)


def chart_key(name):
    """A chart gets a new key after each click, which clears the old click."""
    return f"{name}_{st.session_state.get(name + '_clicks', 0)}"


def handle_click(name, sets):
    event = st.session_state.get(chart_key(name))
    points = event["selection"]["points"] if event else []
    if not points:
        return
    custom = points[0].get("customdata")
    if isinstance(custom, dict):
        custom = list(custom.values())
    value = custom[0] if isinstance(custom, (list, tuple)) and custom else custom
    if sets == "year" and value is not None:
        st.session_state["year"] = int(value)
    elif sets == "country" and value in countries:
        same = st.session_state["country"] == value
        st.session_state["country"] = ALL if same else value
    st.session_state[name + "_clicks"] = st.session_state.get(name + "_clicks", 0) + 1


def show_chart(fig, name, sets="country"):
    fig.update_layout(template="plotly_white", clickmode="event+select", dragmode=False)
    st.plotly_chart(
        fig, width="stretch", key=chart_key(name), selection_mode="points",
        on_select=lambda: handle_click(name, sets),
        config={"displayModeBar": False},
    )


def reset_filters():
    st.session_state["year"] = max_year
    st.session_state["country"] = ALL


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
def fmt(value):
    """Readable number: more decimals for small values."""
    if pd.isna(value):
        return "No data"
    size = abs(value)
    if size >= 100:
        return f"{value:,.0f}"
    if size >= 1:
        return f"{value:,.1f}"
    return f"{value:,.3f}" if size else "0"


def name_list(names):
    return ", ".join(sorted(names))


def top_with_selected(frame, column, n=10):
    """Top n countries, plus the selected country with its rank if it is lower."""
    ranked = frame.dropna(subset=[column]).sort_values(column, ascending=False).reset_index(drop=True)
    ranked["rank"] = ranked.index + 1
    shown = ranked[(ranked["rank"] <= n) | (ranked["country"] == selected_country)].copy()
    shown["label"] = [
        f"{c} (rank {r})" if r > n else c for c, r in zip(shown["country"], shown["rank"])
    ]
    return shown


def tick_labels(shown):
    return [
        f"<b><span style='color:{HIGHLIGHT}'>{label}</span></b>" if c == selected_country else label
        for c, label in zip(shown["country"], shown["label"])
    ]


def ranking_chart(shown, column, axis_label, unit):
    shown = shown.sort_values("rank", ascending=False)
    fig = go.Figure(go.Bar(
        x=shown[column], y=shown["label"], orientation="h",
        marker_color=[HIGHLIGHT if c == selected_country else BLUE_MEDIUM for c in shown["country"]],
        customdata=shown[["country", "rank"]],
        text=[fmt(v) for v in shown[column]], textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{customdata[0]}</b><br>Rank %{customdata[1]}<br>%{text} " + unit + "<extra></extra>",
    ))
    fig.update_layout(height=460, xaxis_title=axis_label, yaxis_title=None,
                      margin=dict(t=20, r=70), showlegend=False)
    fig.update_yaxes(tickvals=shown["label"], ticktext=tick_labels(shown))
    return fig


# ------------------------------------------------------------
# Sidebar
# ------------------------------------------------------------
st.sidebar.header("Dashboard filters")
selected_year = st.sidebar.slider("Select year", min_value=min_year, max_value=max_year, step=1, key="year")
selected_country = st.sidebar.selectbox("Select country", [ALL] + countries, key="country")
st.sidebar.button("Reset filters", on_click=reset_filters, width="stretch")
st.sidebar.caption(
    "Both filters update all eight charts. You can also **click a country** in any chart to select it "
    "(click it again to clear), or **click a point on the trend line** to change the year."
)
has_country = selected_country != ALL

year_data = data[data["year"] == selected_year].copy()
available = year_data.dropna(subset=["co2"]).copy()
missing_co2 = set(countries) - set(available["country"])

# ------------------------------------------------------------
# Header and key indicators
# ------------------------------------------------------------
st.title("🌍 CO2 EMISSIONS EXPLORER")
st.markdown(
    "**Research question:** Who is really responsible for climate change, "
    "and is anyone actually reducing their emissions?"
)
st.caption(
    "Explore territorial fossil-fuel and industrial CO₂ emissions using "
    "Our World in Data country-level records."
)

world = original[(original["country"] == "World") & (original["year"] == selected_year)]["co2"].dropna()
world_total = world.iloc[0] if not world.empty else float("nan")
c1, c2, c3 = st.columns(3)
c1.metric("Global CO₂ emissions", f"{fmt(world_total)} Mt" if pd.notna(world_total) else "No data")
c2.metric("Countries/territories with data", f"{len(countries) - len(missing_co2)} of {len(countries)}")
c3.metric("Selected year", str(selected_year))

if has_country:
    st.markdown(f"#### :orange[{selected_country}] in {selected_year}")
    record = available[available["country"] == selected_country]
    if record.empty:
        st.warning(f"The source reports no CO₂ value for {selected_country} in {selected_year}. "
                   "It is missing from the charts below; this does not mean zero emissions.")
    else:
        record = record.iloc[0]
        rank = int((available["co2"] > record["co2"]).sum()) + 1
        base = data[(data["country"] == selected_country) & (data["year"] == BASE_YEAR)]["co2"].dropna()
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("CO₂ emissions", f"{fmt(record['co2'])} Mt")
        k2.metric("Rank by annual emissions", f"{rank} of {len(available)}")
        k3.metric("CO₂ per person",
                  f"{fmt(record['co2_per_capita'])} t" if pd.notna(record["co2_per_capita"]) else "No data")
        if base.empty or base.iloc[0] == 0:
            k4.metric(f"Change since {BASE_YEAR}", f"No {BASE_YEAR} data" if base.empty else "Not defined")
        else:
            k4.metric(f"Change since {BASE_YEAR}", f"{(record['co2'] / base.iloc[0] - 1) * 100:+.1f}%")

if missing_co2:
    st.info(f"No CO₂ value for {selected_year}: {name_list(missing_co2)}. "
            "Missing values are shown as missing and never counted as zero.")

# ------------------------------------------------------------
# 1. World map
# ------------------------------------------------------------
st.subheader(f"1. CO₂ emissions by country ({selected_year})")
map_df = available.dropna(subset=["iso_code"]).copy()
if not map_df.empty:
    # Log colour scale: on a linear scale China makes almost every other country look the same.
    map_df["colour"] = map_df["co2"].clip(lower=0.01).map(math.log10)
    map_df["value"] = map_df["co2"].map(fmt)
    ticks = [0.01, 0.1, 1, 10, 100, 1000, 10000]
    fig_map = go.Figure(go.Choropleth(
        locations=map_df["iso_code"], z=map_df["colour"], zmin=-2, zmax=math.log10(13000),
        colorscale="Blues", customdata=map_df[["country", "value"]],
        marker_line_color="white", marker_line_width=0.5,
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} Mt CO₂<extra></extra>",
        colorbar=dict(title="CO₂ (Mt)<br>log scale", tickvals=[math.log10(t) for t in ticks],
                      ticktext=["≤0.01", "0.1", "1", "10", "100", "1,000", "10,000"]),
    ))
    chosen = map_df[map_df["country"] == selected_country]
    if not chosen.empty:
        fig_map.add_trace(go.Choropleth(
            locations=chosen["iso_code"], z=[1], showscale=False,
            colorscale=[[0, HIGHLIGHT], [1, HIGHLIGHT]], customdata=chosen[["country", "value"]],
            marker_line_color=HIGHLIGHT, marker_line_width=2,
            hovertemplate="<b>%{customdata[0]}</b> (selected)<br>%{customdata[1]} Mt CO₂<extra></extra>",
        ))
    fig_map.update_geos(projection_type="natural earth", showland=True, landcolor=NO_DATA,
                        showcoastlines=False, showframe=False, showlakes=False)
    fig_map.update_layout(height=570, margin=dict(l=0, r=0, t=10, b=0))
    show_chart(fig_map, "map")
    st.caption("Grey = no data. The colour scale is logarithmic: each labelled step is ten times the one before.")
else:
    st.warning("No mapped country records are available for this year.")

# ------------------------------------------------------------
# 2. Trend
# ------------------------------------------------------------
trend_name = selected_country if has_country else "World"
st.subheader(f"2. CO₂ emissions over time: {trend_name}")
trend = original[
    (original["country"] == trend_name) & original["year"].between(min_year, max_year)
].dropna(subset=["co2"]).sort_values("year")
if not trend.empty:
    colour = HIGHLIGHT if has_country else BLUE_DARK
    fig_trend = go.Figure(go.Scatter(
        x=trend["year"], y=trend["co2"], mode="lines+markers", customdata=trend[["year"]],
        line=dict(color=colour, width=3),
        marker=dict(color=colour, size=[15 if y == selected_year else 7 for y in trend["year"]]),
        hovertemplate="%{x}: %{y:,.4~g} Mt<extra></extra>",
    ))
    fig_trend.add_vline(x=selected_year, line_dash="dot", line_color="#777777",
                        annotation_text=str(selected_year), annotation_position="top")
    fig_trend.update_layout(height=400, margin=dict(t=35), xaxis_title="Year", yaxis_title="CO₂ emissions (Mt)")
    fig_trend.update_yaxes(rangemode="tozero")
    show_chart(fig_trend, "trend", sets="year")
    note = "The dotted line marks the selected year. Click a point to change the year in every chart."
    expected = max_year - min_year + 1
    if len(trend) < expected:
        note += f" {trend_name} has values for {len(trend)} of {expected} years."
    st.caption(note)
else:
    st.warning(f"No trend data is available for {trend_name}.")

# ------------------------------------------------------------
# 3. Top 10 emitters
# ------------------------------------------------------------
st.subheader(f"3. Top 10 CO₂ emitting countries/territories ({selected_year})")
top = top_with_selected(available, "co2")
if not top.empty:
    show_chart(ranking_chart(top, "co2", "CO₂ emissions (Mt)", "Mt"), "top")
    if has_country and (top["rank"] > 10).any():
        st.caption(f"{selected_country} is outside the top 10, so it is added as the last bar with its rank.")
    with st.expander("View top-emitter data"):
        st.dataframe(
            top[["rank", "country", "co2", "co2_per_capita"]].rename(columns={
                "rank": "Rank", "country": "Country/territory", "co2": "CO₂ (Mt)",
                "co2_per_capita": "CO₂ per capita (tonnes/person)"}),
            width="stretch", hide_index=True)

# ------------------------------------------------------------
# 4. Fuel breakdown
# ------------------------------------------------------------
st.subheader(f"4. Coal, oil and gas contributions ({selected_year})")
fuel_columns = [c for c in FUEL_NAMES if c in top.columns]
if fuel_columns and not top.empty:
    fig_fuel = go.Figure()
    for column in fuel_columns:
        fig_fuel.add_trace(go.Bar(
            x=top["label"], y=top[column], name=FUEL_NAMES[column],
            marker=dict(color=FUEL_COLOURS[FUEL_NAMES[column]],
                        opacity=[1 if not has_country or c == selected_country
                                 or selected_country not in set(top["country"]) else 0.35
                                 for c in top["country"]]),
            customdata=top[["country"]],
            hovertemplate="<b>%{customdata[0]}</b><br>" + FUEL_NAMES[column] + ": %{y:,.4~g} Mt<extra></extra>",
        ))
    fig_fuel.update_layout(barmode="stack", height=480, margin=dict(t=20), yaxis_title="CO₂ emissions (Mt)",
                           legend_title="Fuel source")
    fig_fuel.update_xaxes(tickangle=-35, tickvals=top["label"], ticktext=tick_labels(top))
    show_chart(fig_fuel, "fuel")

    chosen = top[top["country"] == selected_country]
    if not chosen.empty:
        row = chosen.iloc[0]
        parts = [f"{FUEL_NAMES[c]} {fmt(row[c])}" + (" Mt" if pd.notna(row[c]) else "") for c in fuel_columns]
        st.markdown(f"**{selected_country}, {selected_year}:** " + " · ".join(parts))
    gaps = [
        f"{row['country']} ({', '.join(FUEL_NAMES[c].lower() for c in fuel_columns if pd.isna(row[c]))})"
        for _, row in top.iterrows() if row[fuel_columns].isna().any()
    ]
    st.caption(
        ("Missing fuel values, not drawn: " + "; ".join(gaps) + ". " if gaps
         else "All countries shown have coal, oil and gas values. ")
        + "Cement, flaring and other industrial CO₂ are not included, so bars are lower than in chart 3."
    )
else:
    st.warning("Fuel-source data is not available for this year.")

# ------------------------------------------------------------
# 5. GDP vs CO2
# ------------------------------------------------------------
complete = data.dropna(subset=["gdp", "co2", "population"])
complete = complete[(complete["gdp"] > 0) & (complete["co2"] > 0) & (complete["population"] > 0)]
gdp_years = complete[complete["year"] <= selected_year]["year"]
if not gdp_years.empty:
    gdp_year = int(gdp_years.max())
    st.subheader(f"5. GDP and CO₂ emissions ({gdp_year})")
    if gdp_year != selected_year:
        st.info(f"The source has no GDP values for {selected_year}. This chart shows {gdp_year}, the latest year available.")
    scatter = complete[complete["year"] == gdp_year].copy()

    # Emitter groups: thirds of average emissions over 2019-2023
    means = data[data["year"].between(2019, 2023)].groupby("country")["co2"].mean().dropna()
    low_limit, high_limit = means.quantile(1 / 3), means.quantile(2 / 3)
    scatter["average"] = scatter["country"].map(means)
    scatter = scatter.dropna(subset=["average"])
    scatter["emitter_group"] = [
        "Low" if v <= low_limit else "Medium" if v <= high_limit else "High" for v in scatter["average"]
    ]
    fig_scatter = px.scatter(
        scatter, x="gdp", y="co2", size="population", size_max=45, color="emitter_group",
        hover_name="country", custom_data=["country"], color_discrete_map=GROUP_COLOURS,
        category_orders={"emitter_group": ["High", "Medium", "Low"]}, log_x=True, log_y=True,
        labels={"gdp": "GDP (international-$ in 2011 prices, log scale)", "co2": "CO₂ emissions (Mt, log scale)",
                "population": "Population", "emitter_group": "Emitter group"},
    )
    if has_country:
        fig_scatter.update_traces(marker_opacity=0.35)
    chosen = scatter[scatter["country"] == selected_country]
    if not chosen.empty:
        row = chosen.iloc[0]
        fig_scatter.add_trace(go.Scatter(
            x=[row["gdp"]], y=[row["co2"]], mode="markers+text", text=[f"<b>{selected_country}</b>"],
            textposition="top center", textfont=dict(color=HIGHLIGHT, size=14), customdata=[[selected_country]],
            marker=dict(color=HIGHLIGHT, size=max(12, 45 * math.sqrt(row["population"] / scatter["population"].max())),
                        line=dict(color="white", width=1)),
            name="Selected", hovertemplate="<b>%{customdata[0]}</b><br>GDP %{x:,.3s}<br>%{y:,.4~g} Mt CO₂<extra></extra>",
        ))
    fig_scatter.update_xaxes(dtick=1)
    fig_scatter.update_yaxes(dtick=1)
    fig_scatter.update_layout(height=540, margin=dict(t=20))
    show_chart(fig_scatter, "scatter")
    with_co2 = data[(data["year"] == gdp_year) & data["co2"].notna()]["country"].nunique()
    st.caption(
        f"Shows the {len(scatter)} of {with_co2} countries that have GDP, population and CO₂ values. "
        "Bubble size is population and both axes are logarithmic. "
        "This is a descriptive association, not evidence that GDP alone causes emissions."
    )
    if has_country and chosen.empty:
        st.warning(f"{selected_country} is not in this chart because a GDP, population or CO₂ value is missing for {gdp_year}.")
else:
    st.subheader("5. GDP and CO₂ emissions")
    st.warning("GDP and CO₂ data are not available for this period.")

# ------------------------------------------------------------
# Analysis section
# ------------------------------------------------------------
st.divider()
st.header("WHO IS REDUCING THEIR EMISSIONS?")

# 6. Change since 1990
st.subheader(f"6. Largest increases and reductions ({BASE_YEAR}–{selected_year})")
if selected_year == BASE_YEAR:
    st.info(f"This chart compares the selected year with {BASE_YEAR}. Choose a later year to see changes.")
else:
    pair = data[data["year"].isin([BASE_YEAR, selected_year])].pivot_table(
        index="country", columns="year", values="co2", aggfunc="first"
    ).reindex(columns=[BASE_YEAR, selected_year])
    comparison = pair.dropna().copy()
    not_compared = set(countries) - set(comparison.index)
    comparison["change"] = comparison[selected_year] - comparison[BASE_YEAR]
    comparison["percent"] = (comparison["change"] / comparison[BASE_YEAR].where(comparison[BASE_YEAR] > 0)) * 100
    comparison["status"] = comparison["change"].map(
        lambda x: "Reduced" if x < 0 else "Increased" if x > 0 else "Unchanged")
    comparison = comparison.reset_index()

    ups = comparison[comparison["change"] > 0].nlargest(15, "change")
    downs = comparison[comparison["change"] < 0].nsmallest(15, "change")
    shown = pd.concat([ups, downs])
    extra = has_country and selected_country not in set(shown["country"]) and selected_country in set(comparison["country"])
    if extra:
        shown = pd.concat([shown, comparison[comparison["country"] == selected_country]])
    shown = shown.sort_values("change")
    shown["label"] = shown["country"]
    fig_changes = go.Figure()
    colours = {"Increased": BLUE_DARK, "Reduced": BLUE_LIGHT, "Unchanged": BLUE_MEDIUM}
    for status, colour in colours.items():
        part = shown[shown["status"] == status]
        if part.empty:
            continue
        fig_changes.add_trace(go.Bar(
            x=part["change"], y=part["label"], orientation="h", name=status,
            marker_color=[HIGHLIGHT if c == selected_country else colour for c in part["country"]],
            customdata=[[c, "no 1990 baseline" if pd.isna(p) else f"{p:+.1f}%"]
                        for c, p in zip(part["country"], part["percent"])],
            text=[f"{'+' if v > 0 else ''}{fmt(v)} Mt" for v in part["change"]],
            textposition="outside", cliponaxis=False,
            hovertemplate="<b>%{customdata[0]}</b><br>%{text} (%{customdata[1]})<extra></extra>",
        ))
    fig_changes.update_layout(height=860, margin=dict(t=20, l=140, r=100),
                              legend=dict(title="Change", y=0.5),
                              xaxis_title=f"Change in CO₂ emissions since {BASE_YEAR} (Mt)")
    fig_changes.update_yaxes(categoryorder="array", categoryarray=shown["label"],
                             tickvals=shown["label"], ticktext=tick_labels(shown))
    show_chart(fig_changes, "changes")
    if extra:
        st.caption(f"{selected_country} is not among the 15 largest increases or reductions, so it is added in its place in the order.")
    a, b, c = st.columns(3)
    a.metric("Countries that reduced", int((comparison["change"] < 0).sum()))
    b.metric("Countries that increased", int((comparison["change"] > 0).sum()))
    c.metric("Unchanged", int((comparison["change"] == 0).sum()))
    if not_compared:
        st.caption(f"Not compared because a {BASE_YEAR} or {selected_year} value is missing: {name_list(not_compared)}.")
    with st.expander(f"View all countries with comparable {BASE_YEAR} and {selected_year} values"):
        st.dataframe(comparison.sort_values("change").rename(columns={
            "country": "Country/territory", BASE_YEAR: f"CO₂ {BASE_YEAR} (Mt)",
            selected_year: f"CO₂ {selected_year} (Mt)", "change": "Change (Mt)",
            "percent": "Change (%)", "status": "Status"}), width="stretch", hide_index=True)
    st.caption("This compares two years only; it does not show whether emissions fell continuously between them.")

# 7. Per capita
st.subheader(f"7. Top 10 CO₂ emissions per person ({selected_year})")
per_capita = top_with_selected(year_data, "co2_per_capita")
if not per_capita.empty:
    show_chart(ranking_chart(per_capita, "co2_per_capita",
                             "CO₂ per capita (tonnes/person)", "tonnes per person"), "per_capita")
    with st.expander("View per-person data"):
        st.dataframe(per_capita[["rank", "country", "co2_per_capita", "co2"]].rename(columns={
            "rank": "Rank", "country": "Country/territory",
            "co2_per_capita": "CO₂ per capita (tonnes/person)", "co2": "Total CO₂ (Mt)"}),
            width="stretch", hide_index=True)
    st.caption("Several of the highest values belong to small populations, where total emissions are low.")
else:
    st.warning("Per-person data is not available for this year.")

# 8. Cumulative
st.subheader(f"8. Cumulative country emissions ({BASE_YEAR}–{selected_year})")
period = data[data["year"].between(BASE_YEAR, selected_year)]
totals = period.groupby("country")["co2"].agg(
    cumulative_co2=lambda s: s.sum(min_count=1), years="count").reset_index()
cumulative = top_with_selected(totals, "cumulative_co2")
if not cumulative.empty:
    show_chart(ranking_chart(cumulative, "cumulative_co2",
                             "Cumulative CO₂ emissions (Mt)", "Mt"), "cumulative")
    note = f"Totals cover {BASE_YEAR}–{selected_year} only, not the full historical period."
    chosen = cumulative[cumulative["country"] == selected_country]
    length = selected_year - BASE_YEAR + 1
    if not chosen.empty and chosen.iloc[0]["years"] < length:
        note += (f" {selected_country} has values for {int(chosen.iloc[0]['years'])} of {length} years, "
                 "so its total is too low.")
    st.caption(note)

# ------------------------------------------------------------
# Notes
# ------------------------------------------------------------
with st.expander("About the data, methods and limitations"):
    st.markdown("""
- **Source:** Our World in Data, *CO₂ and Greenhouse Gas Emissions* dataset.
- **Period:** Dashboard controls cover 1990–2023.
- **Measures:** CO₂ emissions are shown in million tonnes (Mt); per-capita values are tonnes per person.
- **Coverage:** The cleaned dataset contains country and territory records with valid ISO-style codes. The global total comes directly from the source and also includes international aviation and shipping, so it is higher than the sum of the countries.
- **Missing data:** Missing values are retained as missing and are not assumed to be zero. Each chart states what it leaves out.
- **Emitter groups:** Low, Medium and High groups are based on one-third and two-third quantiles of average country CO₂ emissions over 2019–2023. They stay the same for every selected year.
- **Cumulative chart:** Sums the available annual CO₂ values from 1990 to the selected year; it is not a measure of total historical responsibility.
- **Interpretation:** Total, per-capita and cumulative emissions answer different questions. Endpoint changes do not establish continuous reductions or explain the causes of change.
""")
st.markdown("Data source: [Our World in Data – CO₂ and Greenhouse Gas Emissions](https://github.com/owid/co2-data).")
st.caption("CO₂ Emissions Explorer · Interactive data visualization project")
