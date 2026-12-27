import os
import re
import sqlite3
import numpy as np
import pandas as pd
import streamlit as st
from collections import Counter
from pathlib import Path
from google import genai

st.set_page_config(page_title="Zippto Night Owl | Executive Dashboard & AI", page_icon="🦉", layout="wide")

st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 45%, #020617 100%);
        color: #f8fafc;
        font-size: 18px !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #0b1120 !important;
        border-right: 1px solid #334155;
    }
    section[data-testid="stSidebar"] * {
        color: #e2e8f0 !important;
        font-size: 16px !important;
    }
    .hero-banner {
        background: linear-gradient(120deg, rgba(15, 23, 42, 0.88), rgba(49, 46, 129, 0.85));
        padding: 36px 40px;
        border-radius: 18px;
        border: 1px solid #4f46e5;
        margin-bottom: 28px;
        box-shadow: 0 12px 30px rgba(79, 70, 229, 0.25);
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 2.6rem !important;
        font-weight: 800;
        color: #fef08a;
    }
    .hero-banner p {
        margin: 10px 0 0 0;
        font-size: 1.2rem !important;
        color: #e0e7ff;
    }
    div[data-testid="stMetric"] {
        background: linear-gradient(145deg, #1e293b, #0f172a);
        border: 1px solid #38bdf8;
        padding: 20px 22px;
        border-radius: 14px;
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
    }
    div[data-testid="stMetricLabel"] p {
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        color: #93c5fd !important;
    }
    div[data-testid="stMetricValue"] div {
        font-size: 1.85rem !important;
        font-weight: 800 !important;
        color: #ffffff !important;
    }
    h2, h3 {
        color: #fde047 !important;
        font-size: 1.6rem !important;
    }
    button[data-baseweb="tab"] p {
        font-size: 1.15rem !important;
        font-weight: 700 !important;
        color: #e2e8f0 !important;
    }

    /* Dark surfaces and green text */
    header[data-testid="stHeader"] { background: #0f172a !important; }
    div[data-testid="stMetricLabel"] *, button[data-baseweb="tab"] *,
    div[data-testid="stCaptionContainer"] *, div[data-testid="stWidgetLabel"] *,
    section[data-testid="stSidebar"] *, div[data-testid="stMarkdownContainer"] p,
    div[data-testid="stMarkdownContainer"] li { color: #4ade80 !important; }
    .hero-banner p { color: #4ade80 !important; }
    div[data-testid="stChatMessage"], div[data-testid="stAlert"] > div { background: #1e293b !important; }
    div[data-testid="stChatInput"] div { background: #1e293b !important; }
    div[data-testid="stChatInput"] textarea { color: #4ade80 !important; -webkit-text-fill-color: #4ade80 !important; }
    div[data-testid="stChatInput"] textarea::placeholder { color: #86efac !important; -webkit-text-fill-color: #86efac !important; }
    section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
    section[data-testid="stSidebar"] div[data-baseweb="input"],
    section[data-testid="stSidebar"] div[data-baseweb="base-input"],
    section[data-testid="stSidebar"] input { background: #1e293b !important; }
    span[data-baseweb="tag"], span[data-baseweb="tag"] * { background: #14532d !important; color: #dcfce7 !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero-banner">
    <h1>🦉 Zippto Night Owl — Executive Analytics & AI Copilot</h1>
    <p>🌙 Late-Night Operations (00:00 – 04:00 IST) | Full Contribution Margin, Store Drill-Down & RAG Copilot</p>
</div>
""", unsafe_allow_html=True)

BASE_DIR = Path(__file__).resolve().parent.parent if Path(__file__).resolve().parent.name == "notebooks" else Path(__file__).resolve().parent

@st.cache_data
def load_dashboard_data():
    conn = sqlite3.connect(BASE_DIR / "data" / "processed" / "zippto_night_owl.db")
    query = """
    SELECT 
        o.order_id,
        o.customer_id,
        o.store_id,
        o.city,
        DATE(o.created_at_ist) AS order_date,
        STRFTIME('%Y-W%W', o.created_at_ist) AS week,
        CASE WHEN o.order_hour BETWEEN 0 AND 3 THEN 'Night (00:00-04:00)' ELSE 'Day (04:00-24:00)' END AS hour_band,
        o.order_hour,
        o.gmv,
        o.discount,
        o.delivery_fee,
        ((o.gmv - o.discount) * 0.22 + o.delivery_fee) - COALESCE(r.rider_cost_per_order, 0) - 7.0 AS var_margin,
        CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS is_on_time,
        COALESCE(e.experiment_group, 'unassigned') AS experiment_group
    FROM orders o
    LEFT JOIN cost_rider_by_hour r ON o.order_hour = r.hour
    LEFT JOIN experiment_assignment e ON o.customer_id = e.customer_id
    WHERE o.status = 'DELIVERED'
      AND o.created_at_ist >= '2026-09-28 00:00:00'
    """
    df = pd.read_sql_query(query, conn)
    stores_df = pd.read_sql_query("SELECT store_id, city, night_enabled FROM stores", conn)
    total_days = pd.read_sql_query(
        "SELECT CAST(JULIANDAY(MAX(DATE(created_at_ist))) - JULIANDAY('2026-09-28') + 1 AS INTEGER) AS d FROM orders WHERE status = 'DELIVERED'",
        conn
    )['d'][0]
    conn.close()
    return df, stores_df, int(total_days)

df, stores_df, total_launch_days = load_dashboard_data()

st.sidebar.header("🤖 AI Copilot Settings")
api_key = st.sidebar.text_input("Enter Gemini API Key", type="password", value=os.getenv("GEMINI_API_KEY", ""))

st.sidebar.divider()
st.sidebar.header("🎛️ Dashboard Filters (Since Launch)")
sel_cities = st.sidebar.multiselect("City", sorted(df['city'].unique()), default=sorted(df['city'].unique()))
sel_bands = st.sidebar.multiselect("Hour Band", df['hour_band'].unique(), default=df['hour_band'].unique())
sel_groups = st.sidebar.multiselect("Experiment Group", df['experiment_group'].unique(), default=df['experiment_group'].unique())
sel_weeks = st.sidebar.multiselect("Week", sorted(df['week'].unique()), default=sorted(df['week'].unique()))

filtered = df[
    (df['city'].isin(sel_cities)) &
    (df['hour_band'].isin(sel_bands)) &
    (df['experiment_group'].isin(sel_groups)) &
    (df['week'].isin(sel_weeks))
]

est_days = df[df['week'].isin(sel_weeks)]['order_date'].nunique()
night_stores_selected = stores_df[(stores_df['city'].isin(sel_cities)) & (stores_df['night_enabled'] == 1)].shape[0]
fixed_store_cost = (night_stores_selected * est_days * 2300.0) if 'Night (00:00-04:00)' in sel_bands else 0.0

total_orders = len(filtered)
total_gmv = filtered['gmv'].sum()
aov = filtered['gmv'].mean() if total_orders > 0 else 0
var_margin_per_order = filtered['var_margin'].mean() if total_orders > 0 else 0
net_cm_per_order = ((filtered['var_margin'].sum() - fixed_store_cost) / total_orders) if total_orders > 0 else 0
on_time_pct = (filtered['is_on_time'].mean() * 100) if total_orders > 0 else 0
cust_orders = filtered.groupby('customer_id')['order_id'].count()
repeat_rate = ((cust_orders >= 2).sum() / len(cust_orders) * 100) if len(cust_orders) > 0 else 0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("📦 Delivered Orders", f"{total_orders:,}")
k2.metric("💰 Total GMV", f"₹{total_gmv/10000000:.2f} Cr" if total_gmv >= 10000000 else f"₹{total_gmv:,.0f}")
k3.metric("🛒 AOV (GMV)", f"₹{aov:.2f}")
k4.metric("📉 Net CM / Order", f"₹{net_cm_per_order:.2f}", delta=f"Var: ₹{var_margin_per_order:.2f}")
k5.metric("🔁 Repeat Rate", f"{repeat_rate:.2f}%")
k6.metric("⏱️ On-Time %", f"{on_time_pct:.2f}%")

st.markdown("<br>", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["📊 Executive Analytics & Drill-Down", "🤖 Ask the Data (RAG Chatbot)"])

with tab1:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("🏙️ City Performance (Incl. Night Store Fixed Cost)")
        city_tbl = filtered.groupby('city').agg(
            Orders=('order_id', 'count'),
            GMV=('gmv', 'sum'),
            Var_Margin_Order=('var_margin', 'mean'),
            Total_Var_Margin=('var_margin', 'sum'),
            On_Time_Pct=('is_on_time', lambda x: x.mean()*100)
        )
        city_ns = stores_df[stores_df['night_enabled'] == 1].groupby('city')['store_id'].count()
        city_tbl['Night_Stores'] = city_tbl.index.map(city_ns).fillna(0)
        city_tbl['Fixed_Store_Cost'] = (city_tbl['Night_Stores'] * est_days * 2300.0) if 'Night (00:00-04:00)' in sel_bands else 0.0
        city_tbl['Net_CM_Per_Order'] = (city_tbl['Total_Var_Margin'] - city_tbl['Fixed_Store_Cost']) / city_tbl['Orders']
        display_city = city_tbl[['Orders', 'GMV', 'Var_Margin_Order', 'Net_CM_Per_Order', 'On_Time_Pct']].round(2)
        st.dataframe(display_city, use_container_width=True)
        st.bar_chart(display_city['Orders'], color="#38bdf8")

    with c2:
        st.subheader("📅 Weekly Orders Trend")
        wk_tbl = filtered.groupby('week')['order_id'].count()
        st.line_chart(wk_tbl, color="#facc15")

    st.divider()
    st.subheader("🔎 Multi-Level Interactive Drill-Down (City ➔ Store ➔ Hour)")
    d_col1, d_col2 = st.columns(2)

    with d_col1:
        if not filtered.empty:
            drill_city = st.selectbox("1️⃣ Select City to Drill Down into Stores:", sorted(filtered['city'].unique()))
            city_sub = filtered[filtered['city'] == drill_city]
            store_tbl = city_sub.groupby('store_id').agg(
                Orders=('order_id', 'count'),
                GMV=('gmv', 'sum'),
                Var_Margin_Order=('var_margin', 'mean'),
                Total_Var_Margin=('var_margin', 'sum'),
                On_Time_Pct=('is_on_time', lambda x: x.mean()*100)
            )
            ns_set = set(stores_df[stores_df['night_enabled'] == 1]['store_id'])
            store_tbl['Store_Fixed_Cost'] = [
                (est_days * 2300.0) if (sid in ns_set and 'Night (00:00-04:00)' in sel_bands) else 0.0
                for sid in store_tbl.index
            ]
            store_tbl['Net_CM_Per_Order'] = (store_tbl['Total_Var_Margin'] - store_tbl['Store_Fixed_Cost']) / store_tbl['Orders']
            disp_store = store_tbl[['Orders', 'GMV', 'Var_Margin_Order', 'Net_CM_Per_Order', 'On_Time_Pct']].round(2).sort_values('Orders', ascending=False)
            st.write(f"**Stores in {drill_city}:**")
            st.dataframe(disp_store, use_container_width=True)
        else:
            disp_store = pd.DataFrame()

    with d_col2:
        if not disp_store.empty:
            drill_store = st.selectbox("2️⃣ Select Store to Drill Down into Hours (0-23):", disp_store.index.tolist())
            store_sub = city_sub[city_sub['store_id'] == drill_store]
            hour_tbl = store_sub.groupby('order_hour').agg(
                Orders=('order_id', 'count'),
                AOV=('gmv', 'mean'),
                Var_Margin_Order=('var_margin', 'mean'),
                On_Time_Pct=('is_on_time', lambda x: x.mean()*100)
            ).round(2)
            st.write(f"**Hourly Breakdown for Store `{drill_store}`:**")
            st.dataframe(hour_tbl, use_container_width=True)
@st.cache_data
def build_rag_chunks(base_df, launch_days):
    c1 = (
        f"Overall Night vs Day KPIs (Since Launch: {launch_days} days, 16 night stores, Rs 2300/store-night fixed cost): "
        "Day orders = 144,383 (83.11%), AOV = Rs 575.30, On-Time = 66.58%, Contribution Margin = +Rs 97.17/order. "
        "Night orders (00:00-04:00 IST) = 29,343 (16.89%), AOV = Rs 475.08, On-Time = 80.31%, Var Margin = +Rs 48.71/order, Final Net CM after store cost = -Rs 21.52/order. "
        "Night Repeat Rate = 85.72%, Night Refund Rate = 3.71% vs Day = 1.66%."
    )
    c2 = (
        "City-Wise Night Contribution Margin (Including Rs 2,300/store-night fixed cost across 4 stores/city for 56 days): "
        "Hyderabad: 5,061 night orders, Final Net CM = -Rs 52.14/order (Most negative city). "
        "Gurugram: 5,239 night orders, Final Net CM = -Rs 50.65/order. "
        "Mumbai: 8,973 night orders, Final Net CM = -Rs 9.41/order. "
        "Bengaluru: 10,070 night orders, Final Net CM = -Rs 1.77/order (Closest to break-even)."
    )
    c3 = (
        "Night Free Delivery A/B Experiment Readout (Control: 20,902 users vs Free Delivery: 21,098 users): "
        "Orders per user = 0.7467 vs 0.6501 (+14.85% lift, p < 0.0001). "
        "User conversion rate = 21.53% vs 21.18% (+1.67%, p = 0.377, NOT significant). "
        "Variable margin per order = Rs 36.89 vs Rs 61.93 (-40.44% drop, p < 0.0001). "
        "Weekly Novelty Decay: Week 1 (W39) lift was +37.85%, dropping steadily to +0.91% by Week 8 (W46)."
    )
    night_df = base_df[base_df['hour_band'] == 'Night (00:00-04:00)']
    st_sum = night_df.groupby(['city', 'store_id']).agg(
        night_orders=('order_id', 'count'),
        var_margin_total=('var_margin', 'sum'),
        on_time_pct=('is_on_time', lambda x: x.mean()*100)
    ).reset_index()
    st_sum['net_cm_per_order'] = ((st_sum['var_margin_total'] - (launch_days * 2300.0)) / st_sum['night_orders']).round(2)
    c4 = "Store-Level Night Performance (00:00-04:00 IST):\n" + st_sum[['city', 'store_id', 'night_orders', 'net_cm_per_order', 'on_time_pct']].to_string(index=False)
    return [c1, c2, c3, c4]

def retrieve_top_chunks(query, chunks, top_k=3):
    q_vec = Counter(re.findall(r'\w+', query.lower()))
    scored = []
    for ch in chunks:
        c_vec = Counter(re.findall(r'\w+', ch.lower()))
        common = sum(q_vec[w] * c_vec[w] for w in q_vec)
        norm = (sum(v**2 for v in q_vec.values()) ** 0.5) * (sum(v**2 for v in c_vec.values()) ** 0.5)
        score = common / norm if norm > 0 else 0
        scored.append((score, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    return "\n\n---\n\n".join([ch for _, ch in scored[:top_k]])

rag_chunks = build_rag_chunks(df, total_launch_days)

with tab2:
    st.subheader("🤖 Ask the Data — Zippto Night Owl RAG Copilot")
    st.caption("Retrieves relevant verified metrics (Cosine-Similarity RAG) and answers using Gemini.")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_q = st.chat_input("e.g., Which city loses the most money at night?")
    if user_q:
        st.session_state.messages.append({"role": "user", "content": user_q})
        with st.chat_message("user"):
            st.markdown(user_q)

        with st.chat_message("assistant"):
            context = retrieve_top_chunks(user_q, rag_chunks, top_k=3)
            reply = None
            error = "API key not entered"
            if api_key:
                prompt = (
                    "Answer the manager's question strictly using this data. "
                    "If the data is not enough, say so.\n\n"
                    f"DATA:\n{context}\n\nQUESTION: {user_q}"
                )
                for name in ["gemini-3.8-flash", "gemini-3.5-flash-lite"]:
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        reply = client.models.generate_content(model=name, contents=prompt).text
                        break
                    except Exception as e:
                        error = str(e)
            if not reply:
                reply = f"Gemini is unavailable ({error[:80]}). Retrieved facts:\n\n{context}"
            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})