import streamlit as st 
import logging
import json
from set_up import LLM, initialize
import requests

from utils.prompts_and_queries import SQL_GEN_PROMPT

from string import Template

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

metrics_collector, collection, embedding_model, db_engine, db_pool = initialize()

def generate_sql(query):
    logger.info(f"Generating SQL for query: {query}")

    query_embedding = embedding_model.encode(query).tolist() # Use .tolist() for compatibility
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=3,
        include=["documents", "metadatas", "distances"]
    )
    
    # Your existing logic for finding the top match and creating the prompt
    for doc, metadata, distance in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f"Match: {doc}")
        print(f"Metadata: {metadata}")
        print(f"Distance: {distance:.4f}")
        print(f"Similarity Score: {1 - distance:.4f}\n")
    
    top_match = results["metadatas"][0][0]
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

st.title("Medical Query Tool")
query = st.text_input("Ask a question")

if query:
    # 1. Capture the streamed SQL into a variable
    sql_query_parts = st.write_stream(generate_sql(query))
    sql = "".join(sql_query_parts)
    
    # Display the generated SQL to the user
    st.code(sql, language="sql")

    # 2. Use the connection pool to execute the query
    conn = None  # Initialize conn to None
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
        # 3. IMPORTANT: Always return the connection to the pool
        if conn:
            db_pool.putconn(conn)