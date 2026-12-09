import streamlit as st
import pandas as pd
import plotly.express as px
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

NEWS_FEED = "https://news-api.cf.sky.com/feeds/rss/uk.xml"
MEDIA_NS = "http://search.yahoo.com/mrss/"

st.set_page_config(page_title="Data Dashboard", page_icon="📊", layout="wide")

# ───────────────────────── LOAD DATA ─────────────────────────
@st.cache_data(ttl=3600)
def load_data(file):
    df = pd.read_csv(file)
    for c in df.columns:
        if "date" in c.lower():
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df

@st.cache_data(ttl=600)
def load_news(url=NEWS_FEED, limit=10):
    """Fetch an RSS feed and return its newest `limit` items."""
    req = urllib.request.Request(url, headers={"User-Agent": "dashboard-rss-reader"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return parse_news(r.read().decode("utf-8", "replace"), limit)

def parse_news(xml_text, limit=10):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:  # feed uses media: without declaring it
        xml_text = xml_text.replace("<rss ", f'<rss xmlns:media="{MEDIA_NS}" ', 1)
        root = ET.fromstring(xml_text)
    tidy = lambda el, tag: " ".join((el.findtext(tag) or "").split())
    items = []
    for it in root.iter("item"):
        thumb = it.find(f"{{{MEDIA_NS}}}thumbnail")
        try:
            published = parsedate_to_datetime(tidy(it, "pubDate"))
        except (TypeError, ValueError):
            published = None
        items.append({
            "title": tidy(it, "title"),
            "link": tidy(it, "link"),
            "summary": tidy(it, "description"),
            "published": published,
            "image": thumb.get("url") if thumb is not None else None,
        })
    items.sort(key=lambda i: (i["published"] is not None, i["published"]), reverse=True)
    return items[:limit]

uploaded = st.sidebar.file_uploader("📁 Upload your own CSV (optional)", type="csv")
df = load_data(uploaded if uploaded else "data/data.csv")

num_cols = df.select_dtypes("number").columns.tolist()
date_cols = df.select_dtypes("datetime").columns.tolist()
cat_cols = [c for c in df.columns if c not in num_cols + date_cols]

# ───────────────────────── HEADER ─────────────────────────
st.title("📊 Interactive Data Dashboard")
try:
    st.caption(f"Data last updated: {open('data/last_updated.txt').read()}")
except FileNotFoundError:
    pass

# ───────────────────────── SIDEBAR FILTERS ─────────────────────────
st.sidebar.header("🔎 Filters")

if st.sidebar.button("↺ Reset all filters"):
    st.session_state.clear()
    st.rerun()

filtered = df.copy()

# 1. Free-text search
query = st.sidebar.text_input("Search text")
if query and cat_cols:
    mask = filtered[cat_cols].astype(str).apply(
        lambda col: col.str.contains(query, case=False, na=False)
    ).any(axis=1)
    filtered = filtered[mask]

# 2. Category pickers (empty = all)
for col in cat_cols[:2]:
    opts = sorted(df[col].dropna().astype(str).unique())
    if len(opts) <= 300:
        picked = st.sidebar.multiselect(col, opts, placeholder="All")
        if picked:
            filtered = filtered[filtered[col].astype(str).isin(picked)]

# 3. Numeric range slider
if num_cols:
    rng_col = st.sidebar.selectbox("Range filter on", num_cols)
    lo, hi = float(df[rng_col].min()), float(df[rng_col].max())
    if lo < hi:
        sel = st.sidebar.slider(f"{rng_col} range", lo, hi, (lo, hi))
        filtered = filtered[filtered[rng_col].between(*sel)]

# 4. Date range
if date_cols and df[date_cols[0]].notna().any():
    dcol = date_cols[0]
    dmin, dmax = df[dcol].min().date(), df[dcol].max().date()
    dr = st.sidebar.date_input("Date range", (dmin, dmax),
                               min_value=dmin, max_value=dmax)
    if isinstance(dr, tuple) and len(dr) == 2:
        filtered = filtered[filtered[dcol].dt.date.between(dr[0], dr[1])]

if filtered.empty or not num_cols:
    st.warning("No data matches these filters (or no numeric columns). Try resetting.")
    st.stop()

# ───────────────────────── KPI CARDS ─────────────────────────
metric = st.selectbox("📌 Main metric", num_cols)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Rows", f"{len(filtered):,}", delta=f"{len(filtered) - len(df):,} vs all")
k2.metric(f"Total {metric}", f"{filtered[metric].sum():,.1f}")
k3.metric(f"Average {metric}", f"{filtered[metric].mean():,.2f}",
          delta=f"{filtered[metric].mean() - df[metric].mean():,.2f} vs all")
k4.metric(f"Max {metric}", f"{filtered[metric].max():,.1f}")

# ───────────────────────── TABS ─────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["📈 Overview", "🔬 Explore", "🎛️ What-if", "📋 Data", "📰 News"])

agg = "sum"  # default; overridden by the Overview tab's control

# --- TAB 1: Top-N with click-to-drill-down ---
with tab1:
    if cat_cols:
        c1, c2, c3 = st.columns(3)
        group = c1.selectbox("Group by", cat_cols)
        agg = c2.radio("Aggregate", ["sum", "mean", "count"], horizontal=True)
        chart_opts = ["Bar"] if agg == "mean" else ["Bar", "Pie"]
        chart = c3.radio("Chart type", chart_opts, horizontal=True)
        top_n = st.slider("Show top N", 3, 30, 10)

        y_col = "count" if agg == "count" else f"{agg} of {metric}"
        grouped = (filtered.groupby(group)[metric].agg(agg)
                   .nlargest(top_n).rename(y_col).reset_index())

        if chart == "Bar":
            fig = px.bar(grouped, x=group, y=y_col, color=y_col,
                         color_continuous_scale="Blues")
            st.caption("👆 Click a bar to drill down")
            event = st.plotly_chart(fig, on_select="rerun", key="bar_click")
            points = event.selection.points
            if points:
                clicked = points[0]["x"]
                st.subheader(f"🔍 Drill-down: {group} = {clicked}")
                st.dataframe(filtered[filtered[group].astype(str) == str(clicked)])
        else:
            st.plotly_chart(px.pie(grouped, names=group, values=y_col, hole=0.4))
    else:
        st.info("No text columns to group by.")

# --- TAB 2: Trend + scatter explorer ---
with tab2:
    time_col = date_cols[0] if date_cols else next(
        (c for c in num_cols if c.lower() in ("year", "month")), None)
    if time_col:
        st.subheader("Trend over time")
        trend_label = "count" if agg == "count" else f"{agg} of {metric}"
        trend = (filtered.groupby(time_col)[metric].agg(agg)
                 .rename(trend_label).reset_index())
        st.plotly_chart(px.line(trend, x=time_col, y=trend_label, markers=True))

    if len(num_cols) >= 2:
        st.subheader("Relationship explorer")
        a, b, c, d = st.columns(4)
        x = a.selectbox("X axis", num_cols, index=0)
        y = b.selectbox("Y axis", num_cols, index=1)
        colour = c.selectbox("Colour by", ["(none)"] + cat_cols)
        log = d.checkbox("Log scale")
        st.plotly_chart(px.scatter(
            filtered, x=x, y=y,
            color=None if colour == "(none)" else colour,
            log_x=log, log_y=log, opacity=0.7,
            hover_data=cat_cols[:2]))

# --- TAB 3: What-if simulator ---
with tab3:
    st.subheader("What if the metric changed?")
    pct = st.slider(f"Change in {metric} (%)", -50, 100, 10, step=5)
    base = filtered[metric].sum()
    projected = base * (1 + pct / 100)

    w1, w2 = st.columns(2)
    w1.metric("Current total", f"{base:,.1f}")
    w2.metric("Projected total", f"{projected:,.1f}", delta=f"{pct}%")

    comp = pd.DataFrame({"Scenario": ["Current", "Projected"],
                         "Value": [base, projected]})
    st.plotly_chart(px.bar(comp, x="Scenario", y="Value", color="Scenario"))

# --- TAB 4: Data table + download ---
with tab4:
    show_cols = st.multiselect("Columns to show", df.columns.tolist(),
                               default=df.columns.tolist()[:8])
    st.dataframe(filtered[show_cols] if show_cols else filtered)
    st.download_button("⬇️ Download filtered data",
                       filtered.to_csv(index=False), "filtered_data.csv")
    with st.expander("Summary statistics"):
        st.dataframe(filtered.describe())

# --- TAB 5: Top 10 UK headlines from the Sky News RSS feed ---
with tab5:
    st.subheader("📰 Top 10 UK news")
    st.caption("Source: Sky News UK RSS feed · refreshes every 10 minutes")
    try:
        news = load_news()
    except Exception as e:
        st.error(f"Couldn't load the news feed: {e}")
        news = []
    for n, item in enumerate(news, 1):
        img, text = st.columns([1, 4])
        if item["image"]:
            img.image(item["image"], use_container_width=True)
        when = item["published"].strftime("%a %d %b, %H:%M") if item["published"] else ""
        text.markdown(f"**{n}. [{item['title']}]({item['link']})**  \n"
                      f"{item['summary']}  \n:grey[{when}]")
        st.divider()
