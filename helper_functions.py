import psycopg2
import pandas as pd
import json
from queries import DATABASE_SCHEMA_QUERY
import streamlit as st
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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
    with open("processed_json_schema_tables.json", "w") as f:
        json.dump(output_data, f, indent=2)

    return documents, metadatas, ids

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
    with open('json_schema.json', 'w') as f:
        json.dump(json_schema, f, indent=2)
    logger.info("JSON schema written to disk.")

    return json_schema

@st.cache_data
def build_db_schema(_conn,db_info):
    # Extract database schema information
    db_info = extract_db_information(_conn)
    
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