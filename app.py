import streamlit as st
#from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
import psycopg2 
import os
import logging
import requests
import json
import pandas as pd
import json
from sentence_transformers import SentenceTransformer
import chromadb
import helper_functions as hf

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

#os.environ["HF_HOME"] = "/root/.cache/huggingface"
#model_name = "EleutherAI/gpt-neo-1.3B"
#quantization_config = BitsAndBytesConfig(load_in_8bit=True)

# Read models from .env
MODEL = os.getenv("MODEL")
DB=os.getenv("DB")

# try:
#     logger.info("Loading tokenizer...")
#     tokenizer = AutoTokenizer.from_pretrained(model_name)
#     logger.info("Loading model...")
#     model = AutoModelForCausalLM.from_pretrained(model_name) #bitsandbytes quantization requires CUDA
# except Exception as e:
#     logger.error(f"Failed to load model: {e}")
#     st.error(f"Model loading failed: {e}")
#     raise
conn = None
try:
    logger.info("Connecting to database...")
    conn = psycopg2.connect(DB)
    print(DB)
except Exception as e:
    logger.error(f"Database connection failed: {e}")
    st.error(f"Database connection failed: {e}")
    raise

schema = hf.build_db_schema(conn)

# Generate json schema
json_schema = hf.format_to_json(schema)

# Save to file for vector DB embedding
with open('schema_for_llm.json', 'w') as f:
    json.dump(json_schema, f, indent=2)

# Preprocess
documents, metadatas, ids = hf.preprocess_schema(json_schema)

output_data = {"documents": documents, "metadatas": metadatas, "ids": ids}
with open("preprocessed_schema.json", "w") as f:
    json.dump(output_data, f, indent=2)

#create documents embeddings
model = SentenceTransformer('all-mpnet-base-v2')
embeddings = model.encode(documents,show_progress_bar=True, normalize_embeddings=True)
# Store embeddings, metadatas, and ids in ChromaDB
client = chromadb.PersistentClient(path="./chroma_data")
client.delete_collection("db_schema")
collection = client.get_or_create_collection("db_schema")
# Add data only if collection is new or empty
if collection.count() == 0:
    collection.add(
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids
    )
    print("Created new collection 'db_schema' and added data.")
else:
    print("Retrieved existing collection 'db_schema' with", collection.count(), "items.")

def generate_sql(query, schema=schema):
    logger.info(f"Generating SQL for query: {query}")

    query_embedding = model.encode(query)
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
    top_match = results["metadatas"][0][0]
    prompt = f"You are a SQL generator. Generate SQL and nothing else. Generate a SQL query for the following question:\n{query}\n using the following database schema information : \n{top_match}\n SQL:"
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={"model": MODEL, "prompt": prompt},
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
    except Exception as e:
        st.error(f"Query failed: {e}")