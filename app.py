"""Streamlit UI for the Text-to-SQL agent."""

import os
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv

from agent import ask, get_schema

load_dotenv()

st.set_page_config(
    page_title="Text-to-SQL Agent",
    page_icon="🧠",
    layout="wide",
)

st.title("🧠 Text-to-SQL Agent")
st.caption(
    "Ask questions in plain English. The agent writes SQL, runs it, "
    "fixes its own mistakes, and explains the answer."
)

if not os.getenv("OPENAI_API_KEY"):
    st.error("OPENAI_API_KEY not found. Add it to your .env file.")
    st.stop()


# ---------- Sidebar: schema + example questions ----------
with st.sidebar:
    st.header("Database schema")
    try:
        st.code(get_schema(), language="text")
    except Exception:
        st.warning("Database not found. Run `python db_setup.py` first.")
        st.stop()

    st.divider()
    st.markdown("**Try asking:**")
    st.markdown(
        "- Which 5 products had the highest revenue last quarter?\n"
        "- How many orders were cancelled in the last 90 days?\n"
        "- What's the average order value by country?\n"
        "- Which category has the most customers in the US?\n"
        "- Show me the top 10 customers by total spend"
    )


# ---------- Main: question input + results ----------
question = st.text_input(
    "Your question",
    placeholder="e.g., What were the top 5 products by revenue last quarter?",
)

if st.button("Ask", type="primary") and question:
    with st.spinner("Thinking..."):
        result = ask(question)

    # SQL that ended up running (after any self-correction)
    st.subheader("Generated SQL")
    st.code(result["sql"], language="sql")

    retries = result["retries"]
    if retries > 0:
        st.warning(f"Self-corrected the query {retries} time(s) before it ran.")

    if result["error"]:
        st.error(f"Query failed after {retries} retries: {result['error']}")
        st.markdown(f"**What happened:** {result['explanation']}")
    else:
        df = result["result_df"]
        st.subheader("Results")
        st.dataframe(df, use_container_width=True)

        # Heuristic chart — bar chart when there's one categorical + one numeric column
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        non_numeric = [c for c in df.columns if c not in numeric_cols]
        if numeric_cols and non_numeric and 1 <= len(df) <= 50:
            st.subheader("Chart")
            x_col = non_numeric[0]
            y_col = numeric_cols[0]
            fig = px.bar(
                df.head(20),
                x=x_col,
                y=y_col,
                title=f"{y_col} by {x_col}",
            )
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Plain-English answer")
        st.markdown(result["explanation"])

    # Agent trace for transparency
    with st.expander("🔍 Agent trace"):
        for i, step in enumerate(result["steps"], 1):
            label = step.get("step", "?")
            details = {k: v for k, v in step.items() if k != "step"}
            st.markdown(f"**Step {i}: `{label}`**")
            if details:
                st.json(details)
