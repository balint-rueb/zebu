#class contains functions to set up the database connection, extract schema information, and generate descriptions

#database related imports
import psycopg2
import chromadb

from psycopg2 import pool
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

from metrics.metrics_db import DescriptionRun, get_db_enigne
from metrics.metrics_collector import MetricsCollector

#config imports for collector
from utils.configs import chroma_db_config

from sqlalchemy.orm.attributes import flag_modified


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
def init_connection_pool(db_url):
    """
    Initializes and caches a psycopg2 connection pool.
    This function is run only once per application lifecycle.
    """
    try:
        logger.info("Creating new psycopg2 connection pool...")
        connection_pool = psycopg2.pool.SimpleConnectionPool(
            minconn=1,
            maxconn=10,  # Adjust max connections based on your app's needs
            dsn=db_url
        )
        return connection_pool
    except Exception as e:
        logger.error(f"Database connection pool creation failed: {e}")
        st.error(f"Database connection pool creation failed: {e}")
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

def generate_descriptions(json_schema, metrics_collector: MetricsCollector, desc_gen_config_id):
    """
    Generates descriptions and logs them atomically by creating a run first,
    then updating it with final counts.
    """
    logger.info("Starting description generation process...")
    
    # 1. Start a single database session to manage the entire transaction.
    with metrics_collector.get_session() as session:
        # 2. Create the DescriptionRun record FIRST with initial counts of 0.
        new_run = DescriptionRun(
            descr_gen_config_id=desc_gen_config_id,
            hallucinated_tables=0,  # Placeholder
            hallucinated_columns=0 # Placeholder
        )
        session.add(new_run)
        
        # VERY IMPORTANT: Flush the session to send the INSERT to the DB and get the new ID.
        # This does NOT commit the transaction yet.
        session.flush()
        run_id = new_run.id
        logger.info(f"Created new DescriptionRun with temporary ID: {run_id}")

        hallucinated_columns_count = 0

        # Iterate over each table in the schema
        for table_name, table_data in json_schema.items():
            # Pass the session to prevent creating new transactions
            table_id = metrics_collector.get_or_create_target_table(table_name, session=session)
            table_data["table_name"] = table_name
            prompt = Template(DESCR_GEN_PROMPT).substitute(TABLE_SCHEMA=json.dumps(table_data, indent=4))
            logger.info(f"Generating description for table: {table_name}")
            try:
                response = requests.post(
                    "http://ollama:11434/api/generate",
                    json={"model": LLM, "prompt": prompt, "stream": False, "options": {"temperature": 0}},
                    timeout=60
                )
                response.raise_for_status()
                llm_output_str = response.json().get("response", "{}")
                description = json.loads(llm_output_str)

                # 3. Use the new 'run_id' from the record we just created.
                table_desc = description.get("table_description", "")
                json_schema[table_name]["description"] = table_desc
                logger.info(f"Table description for '{table_name}': {table_desc}")
                # 4. Pass the 'session' object to the collector method.
                metrics_collector.get_or_create_table_description(run_id, table_id, table_desc, session=session)

                for col_data in description.get("columns", []):
                    if not isinstance(col_data, dict) or "column_name" not in col_data:
                        continue
                    col_name = col_data["column_name"]

                    if col_name in json_schema[table_name]["columns"]:
                        col_id = metrics_collector.get_or_create_target_column(table_id, col_name, session=session)
                        col_desc = col_data.get("column_description", "")
                        metrics_collector.get_or_create_column_description(run_id, col_id, col_desc, session=session)
                        
                        # Update local schema object
                        json_schema[table_name]["columns"][col_name]["description"] = col_desc
                        json_schema[table_name]["columns"][col_name]["foreign_key_info"] = col_data.get("foreign_key_description", "")
                    else:
                        logger.warning(f"LLM hallucinated column '{col_name}' for table '{table_name}'.")
                        hallucinated_columns_count += 1
            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed for table '{table_name}': {e}")
                continue
            except json.JSONDecodeError:
                logger.error(f"Failed to decode JSON from LLM response for table '{table_name}'.")
                continue

        # 5. After the loop, update the hallucination count on the original object.
        logger.info(f"Final hallucinated columns detected: {hallucinated_columns_count}")
        new_run.hallucinated_columns = hallucinated_columns_count
        
        # The 'with' block will now commit everything: the initial run, all the
        # table/column descriptions, and the final update to the run's count.
        logger.info(f"Updating run {run_id} with final counts and committing transaction.")

    logger.info("Description generation process completed successfully.")
    with open('schemas/json_schema_with_descriptions.json', 'w') as f:
        json.dump(json_schema, f, indent=2)
        logger.info("JSON schema with descriptions written to disk.")
    return json_schema, run_id

# Preprocess JSON to extract relevant fields for more efficient embedding
# and to create a more structured format for the LLM
@st.cache_data
def process_json_schema(schema):
    documents = []
    metadatas = []
    ids = []
    for table_name, table_data in schema.items():
        doc = f"table:{table_name};description:{table_data.get('description', '')}"
        documents.append(doc)
        ids.append(f"{table_name}")
        metadatas.append({
             "type": "table",
             "table_name": table_name
        })
        for col_name, col_data in table_data["columns"].items():
            doc = f"column:{col_name};description:{col_data.get('description', '')};foreign_key_info: {col_data.get('foreign_key_info', '') or ''}"
            documents.append(doc)
            ids.append(f"{table_name}_{col_name}")
            metadatas.append({
                 "type": "column",
                 "table_name": table_name,
                 "column_name": col_name
            })
    # Save to file for inspection
    logger.info("Storing processed json schema...")
    output_data = {"documents": documents, "metadatas": metadatas, "ids": ids}
    with open("schemas/processed_json_schema.json", "w") as f:
        json.dump(output_data, f, indent=2)
    logger.info("Processed JSON schema stored successfully.")
    
    return documents, metadatas, ids


@st.cache_data
def embed_documents(documents,_embedding_model):
    logger.info("Creating document embeddings...")
    return _embedding_model.encode(documents, show_progress_bar=True, normalize_embeddings=True)


@st.cache_resource
def store_embeddings_in_db(documents, metadatas, ids, _client):
    """
    Deletes the existing 'db_schema' collection and creates a new one on every run,
    ensuring a fresh set of embeddings is always used.
    """
    collection_name = "description_emebddings"
    logger.info(f"Recreating ChromaDB collection: '{collection_name}'...")

    try:
        # First, try to delete the collection if it already exists.
        _client.delete_collection(name=collection_name)
        logger.info(f"Successfully deleted existing collection: '{collection_name}'.")
    except Exception:
        # This is expected if the collection doesn't exist on the first run.
        # We can safely ignore this error.
        logger.info(f"Collection '{collection_name}' did not exist, so no deletion was needed.")

    # Now, create a new, empty collection with the same name.
    collection = _client.create_collection(
         name=collection_name,
         configuration=chroma_db_config)
    #currently use default embedding function
    
    # not specifying embedding function means default embedding function is used
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )
    logger.info(f"Added {len(documents)} new items to collection '{collection_name}'.")
    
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
    sql_gen_config_id= collector.get_or_create_sql_gen_config(sql_gen_prompt_id, llm_id)
    selection_process_id = collector.get_or_create_selection_process("most_similar")
    collector.create_target_tables_and_columns(json_schema)
    collector.create_nlq_entries()
    desc_gen_config_id = collector.get_or_create_descr_gen_config(hw_info_id, descr_gen_prompt_id, llm_id)
    return desc_gen_config_id,sim_metric_id,selection_process_id, embedding_model_id, sql_gen_config_id

@st.cache_resource
def initialize():
    """
    Initialize the application by setting up the database connection, embedding model, and ChromaDB client.
    This function is called at the start of the application to ensure all necessary resources are ready.
    """

    embedding_model = get_embedding_model(EMBEDDING_MODEL)
    #initialize elements that should be cached across sessions
    db_pool = init_connection_pool(ELUCID_DB)

    chroma_client = get_chroma_client(VECTOR_DB)

    #1. Get DB info
    # Use a temporary connection from the pool just for the setup process
    conn = None
    try:
        conn = db_pool.getconn() # Get a connection
        #1. Get DB info
        db_info = extract_db_information(conn)
        #2. Build schema
        schema = build_db_schema(db_info)
    finally:
        # IMPORTANT: Always return the connection to the pool when done
        if conn:
            db_pool.putconn(conn)

    #3. format schema to JSON
    json_schema = format_schema_to_json(schema)

    db_engine = get_db_enigne()

    #4. initialize metrics collector
    metrics_collector = MetricsCollector(db_engine)

    #5. collect and insert tables that are independant
    desc_gen_config_id, sim_metric_id, selection_process_id,embedding_model_id, sql_gen_config_id = collect_run_independent_tables(metrics_collector,json_schema)
    
    #6. Ask LLM to generate descriptions for each entry
    json_schema, run_id = generate_descriptions(json_schema,metrics_collector, desc_gen_config_id)

    #4. process json schema so that it can be embedded
    documents, metadatas, ids = process_json_schema(json_schema)

    #5. create embeddings
    #embeddings = embed_documents(documents,embedding_model)

    #6. Create and store emebddings in ChromaDB
    collection = store_embeddings_in_db(documents, metadatas, ids, chroma_client)

    return metrics_collector, collection, embedding_model, db_pool, run_id, sim_metric_id, selection_process_id,embedding_model_id, sql_gen_config_id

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





