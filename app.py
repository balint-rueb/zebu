import streamlit as st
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
from string import Template
from queries import DESCRIPTION_PROMPT

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Read models from .env
LLM = os.getenv("LLM")
DB = os.getenv("DB")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
PATH_TO_DB = os.getenv("PATH_TO_DB")

@st.cache_resource
def get_chroma_client(path_to_db=PATH_TO_DB):
    try:
        logger.info("Connecting to ChromaDB...")
        return chromadb.PersistentClient(path=path_to_db)
    except Exception as e:
        logger.error(f"ChromaDB connection failed: {e}")
        st.error(f"ChromaDB connection failed: {e}")
        raise

@st.cache_resource
def get_db_connection(db_url):
    try:
        logger.info("Connecting to database...")
        return psycopg2.connect(db_url)
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        st.error(f"Database connection failed: {e}")
        raise

@st.cache_resource
def get_embedding_model(model_name='all-mpnet-base-v2'):
    try:
        logger.info("Loading embedding model...")
        return SentenceTransformer(model_name)
    except Exception as e:
        logger.error(f"Failed to load embedding model: {e}")
        st.error(f"Embedding model loading failed: {e}")
        raise

@st.cache_data
def embed_documents(documents):
    logger.info("Creating document embeddings...")
    return embedding_model.encode(documents, show_progress_bar=True, normalize_embeddings=True)

@st.cache_resource
def store_embeddings_in_db(documents, metadatas, ids, embeddings, _client):
    # Store embeddings in ChromaDB
    logger.info("Storing embeddings in ChromaDB...")
    collection = _client.get_or_create_collection("db_schema")
    # Add data only if collection is new or empty
    if collection.count() == 0:
        collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )
        logger.info("Created new collection 'db_schema' and added data.")
    else:
        logger.info("Retrieved existing collection 'db_schema' with", collection.count(), "items.")

    return collection

def generate_descriptions(json_schema):
    #logger.info("Generating descriptions for each table and column...")
    for key, value in json_schema.items():
        value["table_name"] = key
        prompt = Template(DESCRIPTION_PROMPT).substitute(table_schema=json.dumps(value, indent=4))   
        # Send request to LLM API
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={"model": LLM, "prompt": prompt, "stream": False, "options" : {"temperature": 0} },
        )
        if response.status_code != 200:
            #logger.error(f"Failed to generate description for {table}: {response.text}")
            return "Description generation failed"
        else:
            description = response.json().get("response", "")
            print(description)
            description = json.loads(response.json().get("response", ""))
            print(description)
            json_schema[key]["description"] = description["table_description"]
            for col in description["columns"]:
                col_name = col["column_name"]
                col_desc = col["column_description"]
                col_fk_info = col["foreign_key_description"]
                json_schema[key]["columns"][col_name]["description"] = col_desc
                json_schema[key]["columns"][col_name]["foreign_key_info"] = col_fk_info

#initialize elements that should be cached across sessions
conn = get_db_connection(DB)
embedding_model = get_embedding_model(EMBEDDING_MODEL)
chroma_client = get_chroma_client()

#1. Get DB info
db_info = hf.extract_db_information(conn)

#2. Build schema
schema = hf.build_db_schema(conn,db_info)

#3. format schema to JSON
json_schema = hf.format_schema_to_json(schema)

#4. Ask LLM to generate descriptions for each entry
generate_descriptions(json_schema)

#4. process json schema so that it can be embedded
documents, metadatas, ids = hf.process_json_schema(json_schema)

#5. create embeddings
embeddings = embed_documents(documents)

#6. Store embeddings in ChromaDB
collection = store_embeddings_in_db(documents, metadatas, ids, embeddings, chroma_client)


def generate_sql(query, schema=schema):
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
    top_match = results["metadatas"][0][0]
    prompt = f"You are a SQL generator. Generate SQL and nothing else. Generate a SQL query for the following question:\n{query}\n using the following database schema information : \n{top_match}\n SQL:"
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={"model": LLM, "prompt": prompt},
        stream=True
    )
    for line in response.iter_lines():
        if line:
            data = json.loads(line.decode("utf-8"))
            yield data.get("response", "")


    # Update document with generated descriptions



    # # Save to file for inspection
    # logger.info("Storing processed json schema...")
    # output_data = {"documents": documents, "metadatas": metadatas, "ids": ids}
    # with open("processed_json_schema.json", "w") as f:
    #     json.dump(output_data, f, indent=2)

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