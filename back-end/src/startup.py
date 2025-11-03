import logging
from db_engine import SessionLocal

import psycopg2

#database related imports
from utils.db_schema_query import DATABASE_SCHEMA_QUERY
#config imports
from utils.configs import TABLES_TO_EXCLUDE

#data management imports
import pandas as pd
import json

#miscellaneous imports
import logging
import os
from typing import Dict

#repository imports
from repositories import target_connection_pool, metrics_collector

# Set up logging
logger = logging.getLogger(__name__)

# Get the directory where THIS script is located
script_dir = os.path.dirname(__file__)

# Construct the path by going up one level from the script's location
file_path = os.path.join(script_dir, '.', 'json_schema.json')

fk_file_path = os.path.join(script_dir, 'elucid_foreign_keys.json')
def dummy():
     pass
def populate_target_tables_and_columns(json_schema):
    logger.info("Populating target tables with initial data...")
    with SessionLocal() as db:
        try:
            for table_name,columns in json_schema.items():
                table_id = metrics_collector.get_or_create_target_table(db,name=table_name)
                for column_name in columns['columns']:
                    metrics_collector.get_or_create_target_column(db,table_id=table_id,name=column_name)
            logger.info("Target tables populated successfully.")
            db.commit()
        except Exception as e:
                logger.error(f"Failed to populate database during startup: {e}")
                raise e

def run_startup_tasks():
    logger.info("--- Running application startup tasks ---")
    try:
        # Task 1: Generate the JSON schema (blocking call)
        logger.info("Generating database schema from target...")
        db_schema = get_json_schema()
        logger.info("Successfully generated database schema.")

        # Task 2: Populate our database using the schema (blocking call)
        if db_schema:
            populate_target_tables_and_columns(db_schema)
        else:
            logger.warning("DB Schema was empty, skipping database population.")

    except Exception as e:
        logger.critical(f"A critical error occurred during startup tasks: {e}", exc_info=True)
    
    logger.info("--- Application startup tasks finished ---")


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

# Infer foreign keys based on mappings defined in utils json files. These files are maintained manually.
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
    #Checks if the db_info already has foreign key information, Elucid currently does not
    if db_info['foreign_table_name'].notnull().any():
        logger.info("Database schema contains foreign key information. Skipping inference.")
        return db_info
    

    logger.info(f"Loading manual foreign keys...")
    
    # Define expected columns for safety
    expected_cols = ['table_name', 'column_name', 'foreign_table_name', 'foreign_column_name']
    
    try:
        # Load the manual JSON file directly
        with open(fk_file_path, 'r') as f:
            manual_fks_list = json.load(f)
        
        # Convert the list of dictionaries into a DataFrame
        manual_fks_df = pd.DataFrame(manual_fks_list)
        
        if manual_fks_df.empty:
            logger.warning(f"Foregin Key JSON is empty. No foreign keys will be applied.")
            return db_info
        
        # Ensure the DataFrame has the columns we expect
        if not all(col in manual_fks_df.columns for col in expected_cols):
            logger.error(f"FK JSON is missing one of the expected columns: {expected_cols}")
            return db_info # Return original df

    except FileNotFoundError:
        logger.error(f"Error: JSON file not found at {fk_file_path}. Returning original schema.")
        return db_info
    except Exception as e:
        logger.error(f"Error reading {fk_file_path}: {e}. Returning original schema.")
        return db_info
    
    # Merge inferred foreign keys with original dataframe
    db_info = pd.merge(db_info, manual_fks_df, on=['table_name', 'column_name'], how='left', suffixes=('', '_inferred')) #merge requires a suffix if there are overlapping columns
    
    # Combine inferred and original foreign keys
    db_info['foreign_table_name'] = db_info['foreign_table_name_inferred'].combine_first(db_info['foreign_table_name'])
    db_info['foreign_column_name'] = db_info['foreign_column_name_inferred'].combine_first(db_info['foreign_column_name'])
    
    # Drop unnecessary columns
    db_info = db_info.drop(columns=['foreign_table_name_inferred', 'foreign_column_name_inferred'])
    logger.info("Foreign keys applied from manual mappings.")
    logger.info(db_info.to_string())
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
    with target_connection_pool.get_db_connection() as conn:
        #1. Get DB info
        db_info = extract_db_information(conn)
        #2. Exclude specified tables
        logger.info("Excluding specified tables from schema...")
        db_info = db_info[~db_info['table_name'].isin(TABLES_TO_EXCLUDE)]
        #2. Build schema
        schema = build_db_schema(db_info)

    #3. format schema to JSON
    return format_schema_to_json(schema) 