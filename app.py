
import streamlit as st
import pandas as pd
import sqlite3
import os
import re
import plotly.express as px

from groq import Groq
from dotenv import load_dotenv
from database import create_database, get_data


# -------------------------------
# 1. PAGE CONFIGURATION
# -------------------------------

st.set_page_config(
    page_title="Natural Language SQL Dashboard",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 Natural Language to SQL Dashboard")
st.write("Ask questions in simple English and get SQL results.")


# -------------------------------
# 2. SESSION STATE
# -------------------------------

if "query_history" not in st.session_state:
    st.session_state.query_history = []

if "last_result" not in st.session_state:
    st.session_state.last_result = None

if "last_sql" not in st.session_state:
    st.session_state.last_sql = ""

if "last_question" not in st.session_state:
    st.session_state.last_question = ""


# -------------------------------
# 3. DATABASE AND API
# -------------------------------

create_database()

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    st.error("Groq API key not found. Check your .env file.")
    st.stop()

client = Groq(api_key=api_key)

schema = """
Table: students
Columns:
id, name, branch, cgpa, skills,
placement_status, package
"""


# -------------------------------
# 4. GENERATE SQL
# -------------------------------

def generate_sql(question):

    prompt = f"""
    You are an expert SQLite developer.

    Database schema:
    {schema}

    Convert the user's question into SQLite SQL.

    Rules:
    1. Return only SQL.
    2. Only SELECT queries allowed.
    3. Use only students table.
    4. No INSERT, UPDATE, DELETE or DROP.
    5. Do not use markdown.

    Question: {question}
    """

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0
    )

    return response.choices[0].message.content.strip()


# -------------------------------
# 5. EXECUTE SQL SAFELY
# -------------------------------

def execute_sql(query):

    query = query.strip()

    query = re.sub(r"^```sql\s*", "", query, flags=re.I)
    query = re.sub(r"^```\s*", "", query)
    query = re.sub(r"\s*```$", "", query)

    query = query.strip().rstrip(";")

    if not re.match(r"^SELECT\b", query, re.I):
        raise ValueError("Only SELECT queries are allowed.")

    if ";" in query:
        raise ValueError("Multiple SQL statements are not allowed.")

    if re.search(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|PRAGMA)\b",
        query,
        re.I
    ):
        raise ValueError("Unsafe SQL detected.")

    conn = sqlite3.connect(
        "file:students.db?mode=ro",
        uri=True
    )

    try:
        result = pd.read_sql_query(query, conn)
    finally:
        conn.close()

    return result


# -------------------------------
# 6. EXPLAIN SQL QUERY
# -------------------------------

def explain_sql(query):

    prompt = f"""
    Explain this SQLite query in very simple English.
    Explain it step by step.

    SQL Query:
    {query}
    """

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    return response.choices[0].message.content


# -------------------------------
# 7. SIDEBAR NAVIGATION
# -------------------------------

st.sidebar.title("🧠 Navigation")

page = st.sidebar.radio(
    "Select Page",
    [
        "AI SQL Generator",
        "CSV Upload",
        "Query History",
        "Database Overview"
    ]
)


# -------------------------------
# 8. AI SQL GENERATOR
# -------------------------------

if page == "AI SQL Generator":

    st.subheader("Ask Your Database")

    question = st.text_area(
        "Enter your question",
        placeholder="Show students with CGPA above 8"
    )

    if st.button("Generate SQL"):

        if question.strip():

            try:

                with st.spinner("Generating SQL..."):
                    sql = generate_sql(question)

                st.subheader("Generated SQL")
                st.code(sql, language="sql")

                with st.spinner("Executing query..."):
                    result = execute_sql(sql)

                st.session_state.last_result = result
                st.session_state.last_sql = sql
                st.session_state.last_question = question

                st.session_state.query_history.append({
                    "Question": question,
                    "SQL Query": sql,
                    "Records": len(result)
                })

                st.subheader("Query Results")

                st.dataframe(
                    result,
                    use_container_width=True
                )

                st.success(
                    f"{len(result)} records found!"
                )

                st.download_button(
                    label="Download Results as CSV",
                    data=result.to_csv(
                        index=False
                    ).encode("utf-8"),
                    file_name="query_results.csv",
                    mime="text/csv"
                )

                if not result.empty:

                    numeric_columns = result.select_dtypes(
                        include="number"
                    ).columns.tolist()

                    if numeric_columns:

                        selected = st.selectbox(
                            "Select chart column",
                            numeric_columns
                        )

                        fig = px.bar(
                            result,
                            x=result.columns[0],
                            y=selected,
                            title="Query Visualization"
                        )

                        st.plotly_chart(
                            fig,
                            use_container_width=True
                        )

            except Exception as e:

                st.error(f"Error: {e}")

        else:

            st.warning("Please enter a question.")


    # SQL EXPLANATION

    if st.session_state.last_sql:

        st.divider()

        st.subheader("SQL Query Explanation")

        if st.button("Explain SQL Query"):

            try:

                with st.spinner("Explaining SQL..."):

                    explanation = explain_sql(
                        st.session_state.last_sql
                    )

                st.info(explanation)

            except Exception as e:

                st.error(f"Error: {e}")


# -------------------------------
# 9. CSV UPLOAD
# -------------------------------

elif page == "CSV Upload":

    st.subheader("Upload Student Dataset")

    st.write(
        "Upload a CSV file containing student information."
    )

    uploaded_file = st.file_uploader(
        "Choose CSV file",
        type=["csv"]
    )

    required_columns = [
        "id",
        "name",
        "branch",
        "cgpa",
        "skills",
        "placement_status",
        "package"
    ]

    if uploaded_file is not None:

        try:

            uploaded_df = pd.read_csv(uploaded_file)

            st.subheader("CSV Preview")

            st.dataframe(
                uploaded_df.head(),
                use_container_width=True
            )

            if list(uploaded_df.columns) != required_columns:

                st.error(
                    "CSV columns must be exactly: "
                    + ", ".join(required_columns)
                )

            else:

                if st.button("Upload to Database"):

                    conn = sqlite3.connect("students.db")

                    uploaded_df.to_sql(
                        "students",
                        conn,
                        if_exists="replace",
                        index=False
                    )

                    conn.close()

                    st.success(
                        "CSV uploaded successfully!"
                    )

                    st.info(
                        "Your student database is updated."
                    )

        except Exception as e:

            st.error(f"CSV Upload Error: {e}")


# -------------------------------
# 10. QUERY HISTORY
# -------------------------------

elif page == "Query History":

    st.subheader("Previous Query History")

    if st.session_state.query_history:

        history_df = pd.DataFrame(
            st.session_state.query_history
        )

        st.dataframe(
            history_df,
            use_container_width=True
        )

        st.download_button(
            label="Download Query History",
            data=history_df.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="query_history.csv",
            mime="text/csv"
        )

        if st.button("Clear History"):

            st.session_state.query_history = []

            st.success("Query history cleared.")

    else:

        st.info("No query history available yet.")


# -------------------------------
# 11. DATABASE OVERVIEW
# -------------------------------

elif page == "Database Overview":

    st.subheader("Student Database Overview")

    df = get_data()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Students",
        len(df)
    )

    col2.metric(
        "Placed Students",
        len(
            df[df["placement_status"] == "Placed"]
        )
    )

    col3.metric(
        "Average CGPA",
        round(df["cgpa"].mean(), 2)
    )

    st.subheader("Student Records")

    st.dataframe(
        df,
        use_container_width=True
    )

    st.subheader("Placement Distribution")

    fig = px.pie(
        df,
        names="placement_status",
        title="Placement Status"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Branch-wise Student Count")

    branch_fig = px.bar(
        df,
        x="branch",
        title="Students by Branch"
    )

    st.plotly_chart(
        branch_fig,
        use_container_width=True
    )
