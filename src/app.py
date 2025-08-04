import streamlit as st 
import logging
import json
from set_up import LLM, initialize
import requests


from utils.prompts_and_queries import SQL_GEN_PROMPT

from metrics.metrics_db import TargetTable, TargetColumn, TableDescription, ColumnDescription, NLQ
from metrics.metrics_collector import MetricsCollector

from string import Template

from sqlalchemy import select

from app_logic import *

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

#This class aims to contain only the elements neccesary to render the UI

metrics_collector, collection, embedding_model, db_pool,run_id, sim_metric_id, selection_process_id,embedding_model_id,sql_gen_config_id = initialize()

#
# ---Streamlit App---
#

st.title("Medical Query Tool")
# 1. From DB get predefined queries
fetch_nlq_rows = select(NLQ)
nlq_data=[] #save NLQ here, otherwise we woudl have to manage detached ORM objects
with metrics_collector.get_session() as session:
    nlq_rows = session.execute(fetch_nlq_rows).scalars().all() #returns a list of NLQ objects
    for row in nlq_rows:
        nlq_data.append({
            "id": row.id,
            "query": row.query,
            "gold_standard_sql": row.gold_standard_sql or ""
        })
predefined_queries = [ item["query"] for item in nlq_data]
predefined_queries.append("Enter a custom query...")  # Add an option for custom queries

selection = st.selectbox("Select a query from the dropdown or choose 'custom':",
                         options = range(len(predefined_queries)),
                         format_func=lambda x: predefined_queries[x]
                         )

natural_language_query = None
gold_standard_sql = None
nlq_id = None

if selection == len(predefined_queries) - 1:  # Custom query option
     # If custom is chosen, show the text input and optional gold standard area
    natural_language_query = st.text_input(
        "Enter your custom question:",
        key="custom_query_input"
    )
    gold_standard_sql = st.text_area(
        "Optional: Enter the correct 'gold standard' SQL for this query:",
        key="gold_standard_input"
    )
    # Need this if gate so that no empty nlq entry is created. Streamlit will run all the code the first time the app is loaded and every time a widget changes
    if natural_language_query:
        nlq_id = metrics_collector.get_or_create_nlq(
            query=natural_language_query,
            gold_standard_sql=gold_standard_sql,
        )
else:
    natural_language_query = predefined_queries[selection]
    gold_standard_sql = nlq_data[selection]["gold_standard_sql"]
    nlq_id = nlq_data[selection]["id"]
    st.write(f"You selected: {natural_language_query}")

if natural_language_query:
    sql_query_parts = st.write_stream(generate_sql(natural_language_query,collection,metrics_collector,nlq_id,sim_metric_id,selection_process_id))
    sql = "".join(sql_query_parts)

    collect_sql_metrics(metrics_collector,sql,nlq_id,sql_gen_config_id, run_id, selection_process_id)
    
    # Display the generated SQL to the user
    st.code(sql, language="sql")

    # 2. Use the connection pool to execute the query
    conn = None 
    try:
        # Get a fresh connection from the pool
        conn = db_pool.getconn()
        with conn.cursor() as cur:
            cur.execute(sql)
            result = cur.fetchall()
            st.write("Results:")
            st.dataframe(result)
    except Exception as e:
        st.error(f"Query failed: {e}")
    finally:
        if conn:
            db_pool.putconn(conn)