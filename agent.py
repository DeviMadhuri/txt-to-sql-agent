"""
LangGraph agent that turns natural-language questions into SQL,
executes them against DuckDB, retries on errors, and explains
the result in plain English.
"""

from typing import Optional, TypedDict

import duckdb
import pandas as pd
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

from prompts import (
    SQL_GENERATION_PROMPT,
    SQL_FIX_PROMPT,
    EXPLANATION_PROMPT,
    ERROR_EXPLANATION_PROMPT,
)


DB_PATH = "data/ecommerce.duckdb"
MAX_RETRIES = 3


# ---------- State definition ----------

class AgentState(TypedDict):
    question: str
    schema: str
    sql: Optional[str]
    result_df: Optional[pd.DataFrame]
    error: Optional[str]
    explanation: Optional[str]
    retries: int
    steps: list


# ---------- Helpers ----------

def get_schema() -> str:
    """Return a compact textual description of all tables and columns."""
    conn = duckdb.connect(DB_PATH, read_only=True)
    tables = [r[0] for r in conn.execute("SHOW TABLES").fetchall()]
    parts = []
    for table in tables:
        cols = conn.execute(f"DESCRIBE {table}").fetchall()
        col_str = ", ".join(f"{c[0]} {c[1]}" for c in cols)
        parts.append(f"Table {table}: {col_str}")
    conn.close()
    return "\n".join(parts)


def _llm():
    return ChatOpenAI(model="gpt-4o-mini", temperature=0)


def _strip_fences(sql: str) -> str:
    """Strip ```sql ... ``` fences if the model added them despite being told not to."""
    sql = sql.strip()
    if sql.startswith("```"):
        parts = sql.split("```")
        if len(parts) >= 2:
            sql = parts[1]
        if sql.lower().startswith("sql"):
            sql = sql[3:]
        sql = sql.strip()
    return sql


# ---------- Graph nodes ----------

def generate_sql(state: AgentState) -> AgentState:
    prompt = SQL_GENERATION_PROMPT.format(
        schema=state["schema"],
        question=state["question"],
    )
    response = _llm().invoke(prompt)
    state["sql"] = _strip_fences(response.content)
    state["steps"].append({"step": "generate_sql", "sql": state["sql"]})
    return state


def execute_sql(state: AgentState) -> AgentState:
    try:
        conn = duckdb.connect(DB_PATH, read_only=True)
        df = conn.execute(state["sql"]).fetchdf()
        conn.close()
        state["result_df"] = df
        state["error"] = None
        state["steps"].append({"step": "execute_sql", "rows": len(df)})
    except Exception as e:
        state["result_df"] = None
        state["error"] = str(e)
        state["steps"].append({"step": "execute_sql", "error": str(e)})
    return state


def fix_sql(state: AgentState) -> AgentState:
    prompt = SQL_FIX_PROMPT.format(
        schema=state["schema"],
        question=state["question"],
        previous_sql=state["sql"],
        error=state["error"],
    )
    response = _llm().invoke(prompt)
    state["sql"] = _strip_fences(response.content)
    state["retries"] += 1
    state["steps"].append({
        "step": "fix_sql",
        "attempt": state["retries"],
        "sql": state["sql"],
    })
    return state


def explain_result(state: AgentState) -> AgentState:
    if state["error"]:
        prompt = ERROR_EXPLANATION_PROMPT.format(
            question=state["question"],
            sql=state["sql"],
            error=state["error"],
        )
    else:
        preview = state["result_df"].head(10).to_json(orient="records")
        prompt = EXPLANATION_PROMPT.format(
            question=state["question"],
            sql=state["sql"],
            result_preview=preview,
        )
    response = _llm().invoke(prompt)
    state["explanation"] = response.content.strip()
    state["steps"].append({"step": "explain_result"})
    return state


# ---------- Edge logic ----------

def should_retry(state: AgentState) -> str:
    if state["error"] and state["retries"] < MAX_RETRIES:
        return "fix_sql"
    return "explain_result"


# ---------- Build the graph ----------

def build_agent():
    graph = StateGraph(AgentState)
    graph.add_node("generate_sql", generate_sql)
    graph.add_node("execute_sql", execute_sql)
    graph.add_node("fix_sql", fix_sql)
    graph.add_node("explain_result", explain_result)

    graph.set_entry_point("generate_sql")
    graph.add_edge("generate_sql", "execute_sql")
    graph.add_conditional_edges("execute_sql", should_retry)
    graph.add_edge("fix_sql", "execute_sql")
    graph.add_edge("explain_result", END)

    return graph.compile()


def ask(question: str) -> dict:
    """Convenience function for asking the agent a question."""
    agent = build_agent()
    initial_state: AgentState = {
        "question": question,
        "schema": get_schema(),
        "sql": None,
        "result_df": None,
        "error": None,
        "explanation": None,
        "retries": 0,
        "steps": [],
    }
    return agent.invoke(initial_state)
