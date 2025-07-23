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

metrics_collector, collection, embedding_model, db_engine, conn = initialize()

def generate_sql(query):
    logger.info(f"Generating SQL for query: {query}")

    query_embedding = embedding_model.encode(query)
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=3,
        include=["documents", "metadatas", "distances"]
        )
    for doc, metadata, distance in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f"Match: {doc}")
        print(f"Metadata: {metadata}")
        print(f"Distance: {distance:.4f}")
        print(f"Similarity Score: {1 - distance:.4f}\n")
    top_match = results["metadatas"][0][0] #TODO: handle various selection processes 
    prompt = f"You are a SQL generator. Generate SQL and nothing else. Generate a SQL query for the following question:\n{query}\n using the following database schema information : \n{top_match}\n SQL:"
    prompt = Template(SQL_GEN_PROMPT).substitute(QUERY=query, TOP_MATCH=top_match)
    response = requests.post(
        "http://ollama:11434/api/generate",
        json={"model": LLM, "prompt": prompt},
        stream=True
    )
    for line in response.iter_lines():
        if line:
            data = json.loads(line.decode("utf-8"))
            yield data.get("response", "")

st.title("Medical Query Tool")
query = st.text_input("Ask a question")
if query:
    sql = st.write_stream(generate_sql(query))
    try:
        cur = conn.cursor()
        cur.execute(sql)
        st.write("Results:", cur.fetchall())
        cur.close()
        conn.close()
    except Exception as e:
        st.error(f"Query failed: {e}")