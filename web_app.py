import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from deep_translator import GoogleTranslator
from openai import OpenAI

try:
    from streamlit_mic_recorder import speech_to_text
    VOICE_AVAILABLE = True
except Exception:
    VOICE_AVAILABLE = False


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("OPENROUTER_API_KEY")

DB_PATH = BASE_DIR / "business_data.db"

client = None

if API_KEY:
    client = OpenAI(
        api_key=API_KEY,
        base_url="https://openrouter.ai/api/v1"
    )


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="NEXA BI",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# PROFESSIONAL UI
# ============================================================

st.markdown(
    """
    <style>

    .stApp {
        background: #f5f7fb;
    }

    .main .block-container {
        max-width: 1450px;
        padding-top: 1.5rem;
        padding-bottom: 3rem;
    }

    /* SIDEBAR */

    section[data-testid="stSidebar"] {
        background: #ffffff !important;
        border-right: 1px solid #e2e8f0;
    }

    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #172554 !important;
        font-weight: 800 !important;
    }

    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label {
        color: #334155 !important;
    }

    section[data-testid="stSidebar"]
    [data-testid="stFileUploader"] {
        background: #f8fafc !important;
        border: 1px solid #dbeafe !important;
        border-radius: 14px !important;
        padding: 10px !important;
    }

    /* BUTTONS */

    .stButton > button {
        border-radius: 12px !important;
        font-weight: 700 !important;
        min-height: 42px !important;
    }

    /* METRIC AREA */

    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 18px;
        padding: 14px !important;
        min-width: 0 !important;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
    }

    [data-testid="stMetricLabel"] {
        color: #64748b !important;
        font-weight: 700 !important;
    }

    [data-testid="stMetricValue"] {
        color: #0f172a !important;
        font-weight: 800 !important;
        font-size: 1.8rem !important;
        white-space: nowrap !important;
        overflow: visible !important;
    }

    /* INPUT */

    div[data-baseweb="input"] {
        border-radius: 12px;
    }

    /* TABS */

    button[data-baseweb="tab"] {
        font-weight: 700 !important;
    }

    /* DATAFRAME */

    [data-testid="stDataFrame"] {
        border-radius: 14px;
        overflow: hidden;
    }

    /* ALERTS */

    div[data-testid="stAlert"] {
        border-radius: 14px;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# SESSION STATE
# ============================================================

if "df" not in st.session_state:
    st.session_state.df = None

if "history" not in st.session_state:
    st.session_state.history = []

if "last_result" not in st.session_state:
    st.session_state.last_result = None

if "last_sql" not in st.session_state:
    st.session_state.last_sql = ""


# ============================================================
# DATABASE
# ============================================================

def save_database(df):

    conn = sqlite3.connect(DB_PATH)

    df.to_sql(
        "uploaded_data",
        conn,
        if_exists="replace",
        index=False
    )

    conn.close()


def execute_sql(sql):

    conn = sqlite3.connect(DB_PATH)

    try:
        result = pd.read_sql_query(
            sql,
            conn
        )
    finally:
        conn.close()

    return result


# ============================================================
# FILE READER
# ============================================================

def read_uploaded_file(uploaded_file):

    filename = uploaded_file.name.lower()

    if filename.endswith(".csv"):
        return pd.read_csv(uploaded_file)

    if filename.endswith(".xlsx"):
        return pd.read_excel(uploaded_file)

    if filename.endswith(".xls"):
        return pd.read_excel(uploaded_file)

    raise ValueError(
        "Unsupported file format."
    )


# ============================================================
# TRANSLATION
# ============================================================

def translate_question(question):

    try:

        translated = GoogleTranslator(
            source="auto",
            target="en"
        ).translate(question)

        return translated

    except Exception:

        return question


# ============================================================
# SQL SAFETY
# ============================================================

def is_safe_sql(sql):

    if not sql:
        return False

    clean_sql = sql.strip().lower()

    if not clean_sql.startswith("select"):
        return False

    blocked_words = [
        "insert ",
        "update ",
        "delete ",
        "drop ",
        "alter ",
        "truncate ",
        "create ",
        "replace ",
        "attach ",
        "detach ",
        "pragma "
    ]

    for word in blocked_words:

        if word in clean_sql:
            return False

    return True


# ============================================================
# AI SQL GENERATOR
# ============================================================

def generate_sql_with_ai(question, df):

    if client is None:
        return None

    schema_lines = []

    for column in df.columns:

        schema_lines.append(
            f"{column} : {df[column].dtype}"
        )

    schema = "\n".join(
        schema_lines
    )

    prompt = f"""
You are a professional Business Intelligence SQL analyst.

Database engine:
SQLite

Table:
uploaded_data

Available columns:
{schema}

Business question:
{question}

Return ONLY one valid SQLite SELECT query.

Rules:
- Use only uploaded_data.
- Use only available columns.
- SELECT only.
- Never modify the database.
- Never use INSERT.
- Never use UPDATE.
- Never use DELETE.
- Never use DROP.
- Never use ALTER.
- Never use CREATE.
- Never use PRAGMA.
- Return SQL only.
"""

    try:

        response = client.chat.completions.create(
            model="openai/gpt-oss-20b:free",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0
        )

        content = (
            response
            .choices[0]
            .message
            .content
        )

        if not content:
            return None

        content = content.replace(
            "```sql",
            ""
        )

        content = content.replace(
            "```",
            ""
        )

        return content.strip()

    except Exception:

        return None


# ============================================================
# LOCAL SQL FALLBACK
# ============================================================

def generate_local_sql(question, df):

    q = question.lower()

    columns = {
        str(column).lower()
        for column in df.columns
    }


    # HIGHEST PROFIT REGION

    if (
        "region" in q
        and "profit" in q
        and (
            "highest" in q
            or "top" in q
            or "best" in q
            or "more" in q
        )
        and "region" in columns
        and "profit" in columns
    ):

        return """
SELECT
    region,
    SUM(profit) AS total_profit
FROM uploaded_data
GROUP BY region
ORDER BY total_profit DESC
LIMIT 1;
"""


    # SALES BY REGION

    if (
        "region" in q
        and "sales" in q
        and "region" in columns
        and "sales" in columns
    ):

        return """
SELECT
    region,
    SUM(sales) AS total_sales
FROM uploaded_data
GROUP BY region
ORDER BY total_sales DESC;
"""


    # SALES BY CATEGORY

    if (
        "category" in q
        and "sales" in q
        and "category" in columns
        and "sales" in columns
    ):

        return """
SELECT
    category,
    SUM(sales) AS total_sales
FROM uploaded_data
GROUP BY category
ORDER BY total_sales DESC;
"""


    # PROFIT BY CATEGORY

    if (
        "category" in q
        and "profit" in q
        and "category" in columns
        and "profit" in columns
    ):

        return """
SELECT
    category,
    SUM(profit) AS total_profit
FROM uploaded_data
GROUP BY category
ORDER BY total_profit DESC;
"""


    # SALESPERSON HIGHEST PROFIT

    if (
        "salesperson" in q
        and "profit" in q
        and (
            "highest" in q
            or "top" in q
            or "best" in q
        )
        and "salesperson" in columns
        and "profit" in columns
    ):

        return """
SELECT
    salesperson,
    SUM(profit) AS total_profit
FROM uploaded_data
GROUP BY salesperson
ORDER BY total_profit DESC
LIMIT 1;
"""


    # TOP PRODUCTS

    if (
        "product" in q
        and "sales" in q
        and (
            "top" in q
            or "highest" in q
            or "best" in q
        )
        and "product" in columns
        and "sales" in columns
    ):

        return """
SELECT
    product,
    SUM(sales) AS total_sales
FROM uploaded_data
GROUP BY product
ORDER BY total_sales DESC
LIMIT 10;
"""


    # TOTAL SALES

    if (
        "total sales" in q
        and "sales" in columns
    ):

        return """
SELECT
    SUM(sales) AS total_sales
FROM uploaded_data;
"""


    # TOTAL PROFIT

    if (
        "total profit" in q
        and "profit" in columns
    ):

        return """
SELECT
    SUM(profit) AS total_profit
FROM uploaded_data;
"""


    # RETURNS

    if (
        "return" in q
        and "returns" in columns
    ):

        return """
SELECT
    SUM(returns) AS total_returns
FROM uploaded_data;
"""


    return None


# ============================================================
# BUSINESS INSIGHT
# ============================================================

def generate_insight(result):

    if result.empty:

        return "No matching business records were found."


    if len(result) == 1:

        row = result.iloc[0]

        parts = []

        for column in result.columns:

            value = row[column]

            if isinstance(
                value,
                (int, float)
            ):

                value = f"{value:,.2f}"

            parts.append(
                f"{column.replace('_', ' ').title()}: {value}"
            )

        return (
            "🏆 **Key Business Result**\n\n"
            + " | ".join(parts)
        )


    try:

        first_column = result.columns[0]

        second_column = result.columns[1]

        top_name = result.iloc[0][
            first_column
        ]

        top_value = result.iloc[0][
            second_column
        ]

        if isinstance(
            top_value,
            (int, float)
        ):

            top_value = f"{top_value:,.2f}"

        return (
            f"🏆 **Top Performer: {top_name}**\n\n"
            f"💰 **{second_column.replace('_', ' ').title()}: "
            f"{top_value}**\n\n"
            f"📊 {top_name} leads the analysis based on "
            f"{second_column.replace('_', ' ')}."
        )

    except Exception:

        return (
            "💡 The analysis returned multiple "
            "business results."
        )


# ============================================================
# BUSINESS RECOMMENDATION
# ============================================================

def generate_recommendation(result):

    if result.empty:

        return "No recommendation available."


    try:

        first_column = result.columns[0]

        second_column = result.columns[1]

        top_name = result.iloc[0][
            first_column
        ]

        top_value = result.iloc[0][
            second_column
        ]

        if isinstance(
            top_value,
            (int, float)
        ):

            top_value = f"{top_value:,.2f}"

        return (
            f"🎯 **Business Recommendation**\n\n"
            f"Focus on **{top_name}**, which currently leads "
            f"with **{second_column.replace('_', ' ')} "
            f"of {top_value}**.\n\n"
            f"Analyze the products, customers, and salespeople "
            f"contributing to this performance and use those "
            f"patterns to improve lower-performing segments."
        )

    except Exception:

        return (
            "🎯 **Business Recommendation**\n\n"
            "Review the top-performing segments and identify "
            "the products, regions, and salespeople driving "
            "business performance."
        )


# ============================================================
# AUTOMATIC CHART
# ============================================================

def display_chart(result):

    if result.empty:
        return

    if len(result.columns) < 2:
        return

    chart_data = result.copy()

    first_column = chart_data.columns[0]

    second_column = chart_data.columns[1]

    chart_data[second_column] = pd.to_numeric(
        chart_data[second_column],
        errors="coerce"
    )

    chart_data = chart_data.dropna(
        subset=[second_column]
    )

    if len(chart_data) < 2:
        return


    # TRY DATE DETECTION

    date_values = pd.to_datetime(
        chart_data[first_column],
        errors="coerce"
    )

    if (
        date_values.notna().sum()
        >= len(chart_data) * 0.7
    ):

        chart_data[first_column] = date_values

        chart_data = chart_data.sort_values(
            first_column
        )

        chart_data = chart_data.set_index(
            first_column
        )

        st.line_chart(
            chart_data[second_column],
            use_container_width=True
        )

        return


    # CATEGORY / REGION BAR CHART

    chart_data = chart_data.sort_values(
        second_column,
        ascending=False
    )

    chart_data = chart_data.head(10)

    chart_data = chart_data.set_index(
        first_column
    )

    st.bar_chart(
        chart_data[second_column],
        use_container_width=True
    )


# ============================================================
# HEADER
# ============================================================

st.title(
    "🚀 NEXA BI"
)

st.caption(
    "AI-Powered Business Intelligence & Analytics Platform"
)

st.divider()


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.header(
        "📂 Data Center"
    )

    st.success(
        "● SYSTEM READY"
    )

    uploaded_file = st.file_uploader(
        "Upload Business Dataset",
        type=[
            "csv",
            "xlsx",
            "xls"
        ]
    )


    if uploaded_file is not None:

        try:

            uploaded_df = read_uploaded_file(
                uploaded_file
            )

            uploaded_df.columns = [
                str(column).strip()
                for column in uploaded_df.columns
            ]

            st.session_state.df = uploaded_df

            save_database(
                uploaded_df
            )

            st.success(
                f"Loaded {len(uploaded_df):,} records"
            )

            st.info(
                f"{len(uploaded_df.columns)} columns detected"
            )

        except Exception as error:

            st.error(
                f"File error: {error}"
            )


    st.divider()

    st.subheader(
        "🧠 AI Capabilities"
    )

    st.write(
        "✓ Natural Language SQL"
    )

    st.write(
        "✓ Tamil / Hindi / English"
    )

    st.write(
        "✓ Voice Input"
    )

    st.write(
        "✓ Smart Charts"
    )

    st.write(
        "✓ Business Insights"
    )

    st.write(
        "✓ AI Recommendations"
    )

    st.write(
        "✓ SQL Safety"
    )

    st.divider()

    st.caption(
        "NEXA BI v1.0"
    )


# ============================================================
# DATA CHECK
# ============================================================

if st.session_state.df is None:

    st.info(
        "👋 Upload your CSV or Excel business dataset "
        "from the left sidebar to begin."
    )

    st.stop()


df = st.session_state.df.copy()


df.columns = [
    str(column).strip()
    for column in df.columns
]


# ============================================================
# EXECUTIVE METRICS
# ============================================================

st.subheader(
    "📊 Executive Overview"
)


total_sales = 0

total_profit = 0

total_orders = len(df)

total_returns = 0


if "sales" in df.columns:

    total_sales = pd.to_numeric(
        df["sales"],
        errors="coerce"
    ).fillna(0).sum()


if "profit" in df.columns:

    total_profit = pd.to_numeric(
        df["profit"],
        errors="coerce"
    ).fillna(0).sum()


if "returns" in df.columns:

    total_returns = pd.to_numeric(
        df["returns"],
        errors="coerce"
    ).fillna(0).sum()


profit_margin = 0

if total_sales != 0:

    profit_margin = (
        total_profit
        / total_sales
        * 100
    )


metric1, metric2, metric3, metric4, metric5 = st.columns(
    [1.2, 1.2, 1, 1.2, 1]
)


with metric1:

    st.markdown("### 💰")

    st.caption(
        "Total Sales"
    )

    st.markdown(
        f"<h2 style='margin:0; color:#0f172a;'>₹{total_sales:,.0f}</h2>",
        unsafe_allow_html=True
    )


with metric2:

    st.markdown("### 📈")

    st.caption(
        "Total Profit"
    )

    st.markdown(
        f"<h2 style='margin:0; color:#0f172a;'>₹{total_profit:,.0f}</h2>",
        unsafe_allow_html=True
    )


with metric3:

    st.markdown("### 🧾")

    st.caption(
        "Total Orders"
    )

    st.markdown(
        f"<h2 style='margin:0; color:#0f172a;'>{total_orders:,}</h2>",
        unsafe_allow_html=True
    )


with metric4:

    st.markdown("### 📊")

    st.caption(
        "Profit Margin"
    )

    st.markdown(
        f"<h2 style='margin:0; color:#0f172a;'>{profit_margin:.1f}%</h2>",
        unsafe_allow_html=True
    )


with metric5:

    st.markdown("### ↩️")

    st.caption(
        "Returns"
    )

    st.markdown(
        f"<h2 style='margin:0; color:#0f172a;'>{total_returns:,.0f}</h2>",
        unsafe_allow_html=True
    )


st.divider()


# ============================================================
# TABS
# ============================================================

dashboard_tab, ai_tab, data_tab = st.tabs(
    [
        "📊 Dashboard",
        "🤖 AI Analyst",
        "📋 Data Explorer"
    ]
)


# ============================================================
# DASHBOARD
# ============================================================

with dashboard_tab:

    st.subheader(
        "🎛️ Business Filters"
    )

    filtered_df = df.copy()

    filter1, filter2, filter3 = st.columns(3)


    # REGION

    if "region" in df.columns:

        with filter1:

            regions = sorted(
                df["region"]
                .dropna()
                .astype(str)
                .unique()
            )

            selected_regions = st.multiselect(
                "🌍 Region",
                regions
            )

            if selected_regions:

                filtered_df = filtered_df[
                    filtered_df["region"]
                    .astype(str)
                    .isin(selected_regions)
                ]


    # CATEGORY

    if "category" in df.columns:

        with filter2:

            categories = sorted(
                df["category"]
                .dropna()
                .astype(str)
                .unique()
            )

            selected_categories = st.multiselect(
                "📦 Category",
                categories
            )

            if selected_categories:

                filtered_df = filtered_df[
                    filtered_df["category"]
                    .astype(str)
                    .isin(selected_categories)
                ]


    # CUSTOMER SEGMENT

    if "customer_segment" in df.columns:

        with filter3:

            segments = sorted(
                df["customer_segment"]
                .dropna()
                .astype(str)
                .unique()
            )

            selected_segments = st.multiselect(
                "👥 Customer Segment",
                segments
            )

            if selected_segments:

                filtered_df = filtered_df[
                    filtered_df[
                        "customer_segment"
                    ]
                    .astype(str)
                    .isin(selected_segments)
                ]


    st.caption(
        f"Showing {len(filtered_df):,} "
        f"of {len(df):,} records"
    )


    # SALES BY REGION

    if (
        "region" in filtered_df.columns
        and "sales" in filtered_df.columns
    ):

        st.subheader(
            "🌍 Sales by Region"
        )

        region_sales = (
            filtered_df
            .assign(
                sales=pd.to_numeric(
                    filtered_df["sales"],
                    errors="coerce"
                )
            )
            .groupby("region")["sales"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        st.bar_chart(
            region_sales,
            use_container_width=True
        )


    # PROFIT BY CATEGORY

    if (
        "category" in filtered_df.columns
        and "profit" in filtered_df.columns
    ):

        st.subheader(
            "🏆 Profit by Category"
        )

        category_profit = (
            filtered_df
            .assign(
                profit=pd.to_numeric(
                    filtered_df["profit"],
                    errors="coerce"
                )
            )
            .groupby("category")["profit"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        st.bar_chart(
            category_profit,
            use_container_width=True
        )


    # TOP PRODUCTS

    if (
        "product" in filtered_df.columns
        and "sales" in filtered_df.columns
    ):

        st.subheader(
            "🔥 Top 10 Products by Sales"
        )

        top_products = (
            filtered_df
            .assign(
                sales=pd.to_numeric(
                    filtered_df["sales"],
                    errors="coerce"
                )
            )
            .groupby("product")["sales"]
            .sum()
            .sort_values(
                ascending=False
            )
            .head(10)
        )

        st.bar_chart(
            top_products,
            use_container_width=True
        )


# ============================================================
# AI ANALYST
# ============================================================

with ai_tab:

    st.subheader(
        "🤖 AI Business Analyst"
    )

    st.write(
        "Ask your business data a question using natural language."
    )

    st.info(
        "Example: Which region has the highest profit?"
    )


    # VOICE INPUT

    voice_question = ""

    if VOICE_AVAILABLE:

        try:

            voice_question = speech_to_text(
                language="en",
                start_prompt="🎤 Start Voice",
                stop_prompt="⏹️ Stop Voice",
                just_once=True,
                use_container_width=True,
                key="voice_input"
            )

        except Exception:

            voice_question = ""


    question = st.text_input(
        "💬 Business Question",
        value=voice_question or "",
        placeholder=(
            "Example: Which salesperson generated the highest profit?"
        )
    )


    st.caption(
        "You can ask questions in English, Tamil or Hindi."
    )


    if st.button(
        "🚀 Analyze Business Question",
        use_container_width=True
    ):

        if not question.strip():

            st.warning(
                "Please enter a business question."
            )

            st.stop()


        st.session_state.history.append(
            question
        )


        # TRANSLATION

        with st.spinner(
            "🌐 Understanding your question..."
        ):

            english_question = translate_question(
                question
            )


        if (
            english_question.strip().lower()
            != question.strip().lower()
        ):

            st.info(
                f"🌐 Interpreted question: "
                f"{english_question}"
            )


        # AI SQL

        with st.spinner(
            "🤖 Generating SQL..."
        ):

            sql = generate_sql_with_ai(
                english_question,
                df
            )


        # LOCAL FALLBACK

        if sql is None:

            sql = generate_local_sql(
                english_question,
                df
            )

            if sql:

                st.warning(
                    "⚡ AI model unavailable. "
                    "NEXA BI switched to local intelligent analysis mode."
                )


        if sql is None:

            st.error(
                "I couldn't understand this question "
                "for the uploaded dataset."
            )

            st.info(
                "Try: Which region has the highest profit?"
            )

            st.stop()


        # SQL SAFETY

        if not is_safe_sql(sql):

            st.error(
                "🔐 Unsafe SQL query blocked."
            )

            st.stop()


        # SQL

        st.subheader(
            "🔍 Generated SQL"
        )

        st.code(
            sql,
            language="sql"
        )


        # EXECUTION

        try:

            result = execute_sql(
                sql
            )

        except Exception as error:

            st.error(
                f"❌ SQL execution error: {error}"
            )

            st.stop()


        if result.empty:

            st.warning(
                "No results found."
            )

            st.stop()


        st.session_state.last_result = result

        st.session_state.last_sql = sql


        # RESULT

        st.subheader(
            "📊 Query Result"
        )

        st.dataframe(
            result,
            use_container_width=True,
            hide_index=True
        )


        # INSIGHT

        st.subheader(
            "💡 Business Insight"
        )

        insight = generate_insight(
            result
        )

        st.info(
            insight
        )


        # RECOMMENDATION

        st.subheader(
            "🎯 AI Recommendation"
        )

        recommendation = generate_recommendation(
            result
        )

        st.success(
            recommendation
        )


        # CHART

        if len(result) >= 2:

            st.subheader(
                "📈 Smart Visualization"
            )

            display_chart(
                result
            )


        # DOWNLOAD

        result_csv = result.to_csv(
            index=False
        ).encode(
            "utf-8"
        )

        st.download_button(
            "📥 Download Analysis Result",
            data=result_csv,
            file_name="nexa_bi_analysis.csv",
            mime="text/csv",
            use_container_width=True
        )


# ============================================================
# DATA EXPLORER
# ============================================================

with data_tab:

    st.subheader(
        "📋 Data Explorer"
    )

    st.write(
        f"Dataset: **{len(df):,} records** "
        f"× **{len(df.columns)} columns**"
    )


    st.dataframe(
        df,
        use_container_width=True,
        height=550
    )


    st.subheader(
        "🧩 Dataset Structure"
    )


    structure = pd.DataFrame(
        {
            "Column": df.columns,

            "Data Type": [
                str(dtype)
                for dtype in df.dtypes
            ],

            "Missing Values": [
                int(
                    df[column]
                    .isna()
                    .sum()
                )
                for column in df.columns
            ],

            "Unique Values": [
                int(
                    df[column]
                    .nunique()
                )
                for column in df.columns
            ]
        }
    )


    st.dataframe(
        structure,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# QUESTION HISTORY
# ============================================================

st.divider()

with st.expander(
    "🕘 Question History"
):

    if st.session_state.history:

        for number, item in enumerate(
            st.session_state.history,
            start=1
        ):

            st.write(
                f"**{number}.** {item}"
            )

    else:

        st.caption(
            "No business questions asked yet."
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "🚀 NEXA BI — AI-Powered Business Intelligence Platform"
)

st.caption(
    "Natural Language • SQL • Analytics • Visualization • Insights"
)