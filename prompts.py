"""Prompt templates for the SQL agent."""

SQL_GENERATION_PROMPT = """Generate a DuckDB SQL query that answers this question.

Schema:
{schema}

Question: {question}

Rules:
- Return ONLY the SQL query (no explanation, markdown, or fences)
- Use JOINs for multi-table queries
- Alias aggregations clearly (e.g., SUM(quantity * unit_price) AS total_revenue)
- Add LIMIT 100 for unbounded queries
- Use DATE_TRUNC for time filters

SQL:"""


SQL_FIX_PROMPT = """Fix this failing SQL query.

Schema:
{schema}

Question: {question}

Failed SQL:
{previous_sql}

Error:
{error}

Return ONLY the corrected SQL (no explanation or fences).

Corrected SQL:"""


EXPLANATION_PROMPT = """Summarize these query results for a non-technical user.

Question: {question}

SQL:
{sql}

Results (first 10 rows):
{result_preview}

Write 1-3 sentences. Be specific with numbers. Don't restate the question."""


ERROR_EXPLANATION_PROMPT = """Explain why this query failed.

Question: {question}
SQL: {sql}
Error: {error}

Write 1-2 sentences explaining what went wrong and how to rephrase the question."""
