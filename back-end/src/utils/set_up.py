#this class is responsilbe for setting up db connections and generating the json schema from the target DB.

#import env constants
from utils.env import TARGET_DB,VECTOR_DB
from utils.configs import *

#database related imports
import psycopg2.pool
import chromadb
from metrics_db.utils import get_metrics_db_enigne
from utils.db_schema_query import DATABASE_SCHEMA_QUERY
from metrics_db.metrics_collector import MetricsCollector


#data management imports
import pandas as pd
import json

#miscellaneous imports
import logging
import os

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get the directory where THIS script is located
script_dir = os.path.dirname(__file__)

# Construct the path by going up one level from the script's location
file_path = os.path.join(script_dir, '..', 'json_schema.json')

def init_connection_pool(db_url=TARGET_DB):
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
        raise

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
    with open(file_path, 'w') as f:
        json.dump(json_schema, f, indent=2)
    logger.info("JSON schema written to disk.")

    return json_schema

def get_json_schema():
    db_pool = init_connection_pool()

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
    return format_schema_to_json(schema) 

def get_chroma_client(vector_db=VECTOR_DB):
    try:
        logger.info("Connecting to ChromaDB...")
        return chromadb.PersistentClient(path=vector_db)
    except Exception as e:
        logger.error(f"ChromaDB connection failed: {e}")
        raise


def get_metrics_collector():
    db_engine = get_metrics_db_enigne()
    return MetricsCollector(db_engine)
        
