#class contains functions to set up the database connection, extract schema information, and generate descriptions

#database related imports
import psycopg2
import chromadb
import psycopg2 
from utils.prompts_and_queries import DATABASE_SCHEMA_QUERY

#llm related imports
from string import Template
from utils.prompts_and_queries import DESCR_GEN_PROMPT
from sentence_transformers import SentenceTransformer

#data management imports
import pandas as pd
import json

#miscellaneous imports
import streamlit as st
import logging
import requests
import os

#metrics_db import for db set up
from metrics.metrics_db import initialize_metrics_database
from metrics.metrics_collector import MetricsCollector

#config imports for collector
from utils.configs import chroma_db_config


# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# env constants
LLM = os.getenv("LLM")
ELUCID_DB = os.getenv("ELUCID_DB")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
VECTOR_DB = os.getenv("VECTOR_DB")

@st.cache_resource
def get_chroma_client(vector_db):
    try:
        logger.info("Connecting to ChromaDB...")
        return chromadb.PersistentClient(path=vector_db)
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
def extract_db_information(_conn,query = DATABASE_SCHEMA_QUERY):
    logger.info("extracting database schema information...")
    try:
                cs = _conn.cursor()
                cs.execute(query)
                results = cs.fetchall()

                # Create a pandas dataframe from the results
                cs.close()
                return pd.DataFrame(results, columns=[desc[0] for desc in cs.description])
    except psycopg2.Error as e:
                    _conn.rollback()
                    raise e
    except Exception as e:
                        _conn.rollback()
                        raise e

# Infer foreign keys based on naming conventions (e.g., columns ending in '_id')
def infer_foreign_keys(df):
    inferred_fks = []
    tables = df['table_name'].unique()
    for _, row in df.iterrows():
        if row['column_name'].endswith('_id') and row['column_name'] != 'id':
            # Assume column references a primary key 'id' in another table
            target_table = None
            # Heuristic: Match column name (minus '_id') to a table name
            base_name = row['column_name'].replace('_id', '')
            for table in tables:
                if base_name in table or table in base_name:
                    target_table = table
                    break
            if target_table:
                inferred_fks.append({
                    'table_name': row['table_name'],
                    'column_name': row['column_name'],
                    'foreign_table_name': target_table,
                    'foreign_column_name': 'id'
                })
    return pd.DataFrame(inferred_fks)

@st.cache_data
def build_db_schema(db_info):
    # Infer foreign keys
    inferred_fks = infer_foreign_keys(db_info)
    
    # Merge inferred foreign keys with original dataframe
    db_info = pd.merge(db_info, inferred_fks, on=['table_name', 'column_name'], how='left', suffixes=('', '_inferred'))
    
    # Combine inferred and original foreign keys
    db_info['foreign_table_name'] = db_info['foreign_table_name_inferred'].combine_first(db_info['foreign_table_name'])
    db_info['foreign_column_name'] = db_info['foreign_column_name_inferred'].combine_first(db_info['foreign_column_name'])
    
    # Drop unnecessary columns
    db_info = db_info.drop(columns=['foreign_table_name_inferred', 'foreign_column_name_inferred'])
    
    return db_info

@st.cache_data
def format_schema_to_json(df):
    json_schema = {}
    for table in df['table_name'].unique():
        table_data = df[df['table_name'] == table]
        columns = {}
        for _, row in table_data.iterrows():
            col_info = {
                "type": row['data_type'],
                "nullable": row['is_nullable'] == 'YES',
                "constraints": [row['constraint_type']] if pd.notnull(row['constraint_type']) else []
            }
            if pd.notnull(row['foreign_table_name']):
                col_info["foreign_key"] = {
                    "table": row['foreign_table_name'],
                    "column": row['foreign_column_name']
                }
            columns[row['column_name']] = col_info
        json_schema[table] = {"columns": columns}

    # Save to file for inspection
    logger.info("Writing JSON schema to disk...")
    with open('schemas/json_schema.json', 'w') as f:
        json.dump(json_schema, f, indent=2)
    logger.info("JSON schema written to disk.")

    return json_schema

def generate_descriptions(metrics_collector,json_schema):
    logger.info("Generating descriptions for each table and column...")
    for key, value in json_schema.items():
        value["table_name"] = key
        prompt = Template(DESCR_GEN_PROMPT).substitute(TABLE_SCHEMA=json.dumps(value, indent=4))   
        # Send request to LLM API
        response = requests.post(
            "http://ollama:11434/api/generate",
            json={"model": LLM, "prompt": prompt, "stream": False, "options" : {"temperature": 0} },
        )
        if response.status_code != 200:
            #logger.error(f"Failed to generate description for {table}: {response.text}")
            return "Description generation failed"
        else:
            description = json.loads(response.json().get("response", ""))
            json_schema[key]["description"] = description["table_description"]
            for col in description["columns"]:
                col_name = col["column_name"]
                col_desc = col["column_description"]
                col_fk_info = col["foreign_key_description"]
                json_schema[key]["columns"][col_name]["description"] = col_desc
                json_schema[key]["columns"][col_name]["foreign_key_info"] = col_fk_info

# Preprocess JSON to extract relevant fields for more efficient embedding
# and to create a more structured format for the LLM
@st.cache_data
def process_json_schema(schema):
    documents = []
    metadatas = []
    ids = []
    for table_name, table_data in schema.items():
        for col_name, col_data in table_data["columns"].items():
            col_type = col_data["type"]
            nullable = col_data["nullable"]
            constraints = col_data["constraints"]
            fk = col_data.get("foreign_key", {})
            description = col_data.get("description", "")
            fk_info = col_data.get("foreign_key_info", "")
            fk_str = f"{fk['table']}.{fk['column']}" if fk else ""
            # String for embedding
            doc = f"table: {table_name}, column: {col_name}, type: {col_type}, nullable: {nullable}, constraints: {constraints}, description: {description}, foreign_key: {fk_str}, foreign_key_info: {fk_info}" if fk else f"table: {table_name}, column: {col_name}, type: {col_type}, nullable: {nullable}, constraints: {constraints}, description: {description}, foreign_key_info: {fk_info}"
            documents.append(doc)
            # Metadata with serialized foreign_key
            metadatas.append({
                "table": table_name,
                "column": col_name,
                "type": col_type,
                "nullable": nullable,
                "constraints": json.dumps(constraints),
                "foreign_key": json.dumps(fk) if fk else "",
                "description": description,
                "foreign_key_info": fk_info if fk_info is not None else ""
            })
            ids.append(f"{table_name}_{col_name}")
    return documents, metadatas, ids


@st.cache_data
def embed_documents(documents,embedding_model):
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

def collect_run_independent_tables(collector: MetricsCollector,json_schema: dict):
    """
    Collects and inserts independent tables into the metrics database.
    This function is called to ensure that tables that do not depend on others are processed first.
    """

    embedding_model_id = collector.get_or_create_embedding_model(EMBEDDING_MODEL)
    hw_info_id= collector.get_or_create_hardware_info()
    llm_id = collector.get_or_create_llm(LLM)
    sim_metric_id = collector.get_or_create_sim_metric()
    descr_gen_prompt_id = collector.get_or_create_descr_gen_prompt(DESCR_GEN_PROMPT)
    sql_gen_prompt_id = collector.get_or_create_sql_gen_prompt()
    selection_process_id = collector.get_or_create_selection_process("most_similar")
    collector.create_target_tables_and_columns(json_schema)
    collector.create_nlq_entries()
    collector.get_or_create_descr_gen_config(hw_info_id, descr_gen_prompt_id, llm_id)

def initialize():
    """
    Initialize the application by setting up the database connection, embedding model, and ChromaDB client.
    This function is called at the start of the application to ensure all necessary resources are ready.
    """

    embedding_model = get_embedding_model(EMBEDDING_MODEL)
    #initialize elements that should be cached across sessions
    conn = get_db_connection(ELUCID_DB)

    chroma_client = get_chroma_client()

    #1. Get DB info
    db_info = extract_db_information(conn)

    #2. Build schema
    schema = build_db_schema(db_info)

    #3. format schema to JSON
    json_schema = format_schema_to_json(schema)

    db_engine = initialize_metrics_database()

    #4. initialize metrics collector
    metrics_collector = MetricsCollector(db_engine)

    #5. collect and insert tables that are independant
    collect_run_independent_tables(metrics_collector,json_schema)

    #6. collect target tables and columns
    metrics_collector.create_target_tables_and_columns(json_schema)
    
    #6. Ask LLM to generate descriptions for each entry
    generate_descriptions(metrics_collector,json_schema)

    #4. process json schema so that it can be embedded
    documents, metadatas, ids = process_json_schema(json_schema)

    #5. create embeddings
    embeddings = embed_documents(documents,embedding_model)

    #6. Store embeddings in ChromaDB
    collection = store_embeddings_in_db(documents, metadatas, ids, embeddings, chroma_client)

    return metrics_collector, collection, embedding_model, db_engine, conn

# Preprocess JSON to combine columns into one string per table
@st.cache_data
def preprocess_json_schema_per_table(schema):
    documents = []
    metadatas = []
    ids = []
    # Table-level embeddings
    for table_name, table_data in schema.items():
        col_names = [col["name"] for col in table_data["columns"]]
        doc = f"table: {table_name}, columns: {', '.join(col_names)}"
        documents.append(doc)
        metadatas.append({
            "type": "table",
            "table": table_name,
            "columns": json.dumps(table_data["columns"])
        })
        ids.append(f"table_{table_name}")

    #Save to file for inspection
    logger.info("Storing processed json schema...")
    output_data = {"documents": documents, "metadatas": metadatas, "ids": ids}
    with open("schemas/processed_json_schema_tables.json", "w") as f:
        json.dump(output_data, f, indent=2)

    return documents, metadatas, ids





