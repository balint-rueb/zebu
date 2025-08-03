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

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

#This class aims to contain only the elements neccesary to render the UI

metrics_collector, collection, embedding_model, db_pool,run_id, sim_metric_id, selection_process_id,embedding_model_id,sql_gen_config_id = initialize()

def collect_similarity_metrics(results,nlq_id):
    # In this function I create the TableSimScore and ColumnSimScore objects.
    # These objects require table/column_description_id, score, sim_metric_id,nlq_id
    # This function is called after we select the most similar embeddings for a given NLQ. After that we can collect the similarity scores of those most similar embeddings.
    logger.info("Collecting similarity metrics...")
    for metadata, distance in zip(results["metadatas"][0], results["distances"][0]):
        #create SQL query to retrieve table id
        # we need table ID to retrieve the table_description_id from TableDescription
        table_name = metadata.get("table_name")
        table_id = metrics_collector.execute_query(select(TargetTable.id).where(TargetTable.name == table_name)).scalar()
        db_element_type  = metadata["type"]
        #metadata stores type which can be "table" or "column"
        match db_element_type:
            case "table":
                logger.info(f"Collecting similarity metrics for table: {table_name}")
                table_description_id =metrics_collector.execute_query(select(TableDescription.id).where(TableDescription.target_table_id == table_id, TableDescription.description_run_id == run_id)).scalar()
                metrics_collector.get_or_create_table_sim_score(
                    table_description_id=table_description_id,
                    similarity_score=distance,  # keep as distance for now, effectively a similarity score
                    sim_metric_id=sim_metric_id,
                    nlq_id=nlq_id
                )
            case "column":
                logger.info(f"Collecting similarity metrics for column: {metadata['column_name']}")
                # First, get the target_column_id
                target_column_id = metrics_collector.execute_query(
                    select(TargetColumn.id).where(
                        TargetColumn.name == metadata["column_name"],
                        TargetColumn.table_id == table_id
                    )
                ).scalar()
                column_description_id = metrics_collector.execute_query(select(ColumnDescription.id).where(ColumnDescription.target_column_id == target_column_id, ColumnDescription.description_run_id == run_id)).scalar()
                metrics_collector.get_or_create_column_sim_score(
                    column_id=column_description_id,
                    similarity_score=distance,  # keep as distance for now, effectively a similarity score
                    sim_metric_id=sim_metric_id,
                    nlq_id=nlq_id
                )
def select_top_match(results):
    match selection_process_id:
        case 1:
            logger.info("In selection process 1: Selecting single top match based on distance")
            top_match = results["documents"][0][0]
            logger.info(f"Top match selected: {top_match}")
            return top_match
        case _:
            logger.info("In backup selection process: Selecting single top match based on distance")
            top_match = results["documents"][0][0]
            logger.info(f"Top match selected: {top_match}")
            return top_match
    
                        
def generate_sql(query,nlq_id):
    results = collection.query(
        query_texts=[query],
        n_results=10, #large number to store most results
        include=["documents", "metadatas", "distances"]
    )
    #To-Do: collect similarity scores
    collect_similarity_metrics(results,nlq_id)
    
    for doc, metadata, distance in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f"Match: {doc}")
        print(f"Metadata: {metadata}")
        print(f"Distance: {distance:.4f}")
        print(f"Similarity Score: {1 - distance:.4f}\n")
    
    top_match = select_top_match(results)
    prompt = Template(SQL_GEN_PROMPT).substitute(QUERY=query, TOP_MATCH=top_match)
    
    response = requests.post(
        "http://ollama:11434/api/generate",
        json={"model": LLM, "prompt": prompt, "stream": True},
    )
    response.raise_for_status() # Check for HTTP errors

    for line in response.iter_lines():
        if line:
            data = json.loads(line.decode("utf-8"))
            yield data.get("response", "")

def collect_sql_metrics(sql,nlq_id):
    # To-Do: Collect SQL metrics
    # This function can be expanded to collect metrics related to the generated SQL query
    logger.info(f"Collecting SQL metrics for NLQ ID {nlq_id} with SQL: {sql}")
    # Example: Store the SQL query in a database or log it
    metrics = {"test": "value"}
    metrics_collector.get_or_create_sql_gen_metrics(
        nlq_id=nlq_id,
        sql_gen_config_id=sql_gen_config_id,
        description_run_id=run_id,
        selection_process_id= selection_process_id,
        generated_sql=sql,
        metrics=metrics
    )
    logger.info("SQL metrics collected successfully.")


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
    sql_query_parts = st.write_stream(generate_sql(natural_language_query,nlq_id))
    sql = "".join(sql_query_parts)

    collect_sql_metrics(sql, nlq_id)
    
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