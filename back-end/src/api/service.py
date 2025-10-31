#contains functionality so that endpoints defined in router.py dont contain any heavy logic or import database/model modules

#misc imports
import logging
import json
import requests
from string import Template
from typing import List, Dict
import os
import pandas as pd
import psycopg2

#import metrics database related modules
from metrics_db.models import *
from repositories import metrics_collector

#import sqlachlemy related modules
from sqlalchemy import select
from sqlalchemy.orm import Session

#import pydantic models to handle request bodies
from api.pydantic_models import DescriptionGenConfig, EmbeddingConfig, SQLGenerationConfig

#import chromadb related modules
from chromadb.utils import embedding_functions
from utils.configs import chroma_db_config

#import singletons from repositories to ensure only one instance is used across the app
from repositories import chroma_client, target_connection_pool


logger = logging.getLogger(__name__)


def collect_similarity_metrics(metrics_collector,results,nlq_id, sim_metric_id):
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
def select_top_match(results,selection_process_id):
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

def collect_sql_metrics(metrics_collector,sql,nlq_id,sql_gen_config_id, run_id, selection_process_id):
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

def get_description_generation_prompts(db: Session):
    query = select(DescriptionGenerationPrompt)
    rows = db.execute(query).scalars().all()
    result = {}
    for row in rows:
        logger.info(f"Prompt ID: {row.id}")
        result[row.id] = row.prompt
    return result
    

def process_description_gen_config(config: DescriptionGenConfig, db: Session) -> int:
    logger.info("Processing description generation configuration...")
    #extract individual components from config
    hw_info = config.hardware_info
    model_params = config.model_params
    model_name = config.model_name
    prompt_id = config.prompt_id
    #Check if an existing config with the same values exist which is done in several steps:
    #1. Check if the hardware configuration exists. If not, create it.
    hw_id,new_hw = metrics_collector.get_or_create_hardware_info(
        db=db,
        **hw_info.model_dump()
    )
    #2. Check if the model params exist. If not, create it.
    model_params_id,new_model_params = metrics_collector.get_or_create_model_params(
        db=db,
        model_params= model_params.model_dump()
    )
    #3. Check if the LLM exists. If not, create it.
    llm_id = metrics_collector.get_or_create_llm(
        db=db,
        model_name=model_name
    )
    #4. The prompt always exists as it is selected from existing prompts.
    #5. Check if the description generation configuration exists. If not, create it.
    description_generation_config_id = metrics_collector.get_or_create_description_generation_config(
        db=db,
        hw_id=hw_id,
        prompt_id=prompt_id,
        llm_id=llm_id,
        model_params_id=model_params_id
    )
    return description_generation_config_id


def check_runs(id: int,db: Session) -> dict:

    #context of back-end container are the contents of the file, so back-end itsself is not included
    #app is root of container, then we have all the sub directories within back-end next (e.g src)
    DESCR_PATH = './src/generated_descriptions/'
    available_files = set()
    try:
        for _, _, files in os.walk(DESCR_PATH):
            for filename in files :
                if filename.endswith('.json'):
                    available_files.add(filename)
    except FileNotFoundError:
        logger.error(f"Directory not found: {DESCR_PATH}")
        return {} # Can't proceed if the directory doesn't exist

    logger.info(f"Identifying description runs for config ID: {id}")
    query = select(DescriptionRun).where(DescriptionRun.description_generation_config_id == id)
    rows = db.execute(query).scalars().all()

    logger.info(f"Avail. files {available_files}")
    
    result = {}
    
    # For each database row, perform a fast check against the set of filenames.
    for row in rows:
        config_id = row.description_generation_config_id
        run_id = row.run
        
        expected_filename = f"descr_config_id_{config_id}_run_{run_id}.json"
        logger.info(f"Expected filename: {expected_filename}")
        logger.info(f"Config id: {id}")
        logger.info(f"Run id: {run_id}")

        
        if expected_filename in available_files:
            logger.info(f"Match found for run {run_id}: {expected_filename}")
            try:
                full_path = os.path.join(DESCR_PATH, expected_filename)
                logger.info(f"Full path to file: {full_path}")
                with open(full_path) as f:
                    result[run_id] = json.load(f)
            except Exception as e:
                logger.error(f"Could not read or parse file {expected_filename}: {e}")
        else:
            logger.debug(f"File not found on disk for run {run_id}: {expected_filename}")

    return result

def generate_descriptions(id: int, db: Session):
    """
    Generates descriptions and logs them atomically by creating a run first,
    then updating it with final counts.
    """
    logger.info("Starting description generation process...")

    json_schema = {}
    with open("./src/json_schema.json") as f:
        json_schema = json.load(f)

    DESCRIPTION_GENERATION_PROMPT = ""

    query = select(DescriptionGenerationConfig).where(DescriptionGenerationConfig.id == id)
    
    # 2. Execute the query to get the single configuration object.
    config_object = db.execute(query).scalar_one_or_none()
    

    # The prompt object is available at config_object.prompt
    # The actual prompt text is at config_object.prompt.prompt
    if config_object is None:
        logger.error(f"No DescriptionGenConfig found with ID {id}")
        raise ValueError(f"No DescriptionGenConfig found with ID {id}")
    DESCRIPTION_GENERATION_PROMPT = config_object.prompt.prompt
    logger.info(f"Using prompt ID {config_object.prompt_id}: {DESCRIPTION_GENERATION_PROMPT}")
    model = config_object.llm.model_name
    model_params = config_object.model_parameters.to_dict()

        
    
    # 1. Start a single database session to manage the entire transaction.
   
    # 2. Create the DescriptionRun record FIRST with initial counts of 0.
    new_run = DescriptionRun(
        description_generation_config_id=id,
        hallucinated_tables=0,  # Placeholder
        hallucinated_columns=0 # Placeholder
    )
    db.add(new_run)
    
    # VERY IMPORTANT: Flush the session to send the INSERT to the DB and get the new ID.
    # This does NOT commit the transaction yet.
    db.flush()
    run_id = new_run.id
    run_num = new_run.run 
    logger.info(f"Created new DescriptionRun with temporary ID: {run_id}")
    logger.info(f"Run number: {new_run.run}")

    hallucinated_columns_count = 0

    #TODO: implement different description generation strategies
    # Iterate over each table in the schema
    for table_name, table_data in json_schema.items():
        # Pass the session to prevent creating new transactions
        table_id = metrics_collector.get_or_create_target_table(db,table_name )
        table_data["table_name"] = table_name
        prompt = Template(DESCRIPTION_GENERATION_PROMPT).substitute(TABLE_SCHEMA=json.dumps(table_data, indent=4))
        logger.info(f"Generating description for table: {table_name}")
        payload={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options":model_params
        }
        logger.info(f"Sending request to LLM with payload: {payload}")
        try:
            response = requests.post(
                "http://ollama:11434/api/generate",
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            logger.debug(response.text)
            llm_output_str = response.json().get("response", "{}")
            logger.info(f"LLM output for table '{table_name}': {llm_output_str}")
            description = json.loads(llm_output_str)
        
            # 3. Use the new 'run_id' from the record we just created.
            table_desc = description.get("table_description", "")
            json_schema[table_name]["description"] = table_desc
            logger.info(f"Table description for '{table_name}': {table_desc}")
            # 4. Pass the 'session' object to the collector method.

            #TODO: save/collect table description id!
            table_description_id = metrics_collector.get_or_create_table_description(db,run_id, table_id, table_desc)

            for col_data in description.get("columns", []):
                if not isinstance(col_data, dict) or "column_name" not in col_data:
                    continue
                col_name = col_data["column_name"]
                logger.info(f"Processing column '{col_name}' for table '{table_name}'")

                #checks if the column exists in the original schema
                if col_name in json_schema[table_name]["columns"]:
                    col_id = metrics_collector.get_or_create_target_column(db,table_id, col_name)
                    col_desc = col_data.get("column_description", "")
                    col_desc = col_desc if col_desc is not None else ""
                    logger.info(f"Column '{col_name}' has description '{col_desc}'")
                    metrics_collector.get_or_create_column_description(db,run_id, col_id, col_desc)
                    
                    # Update local schema object
                    json_schema[table_name]["columns"][col_name]["description"] = col_desc
                    json_schema[table_name]["columns"][col_name]["foreign_key_info"] = col_data.get("foreign_key_description", "")
                else:
                    #column doesnt exist in original schema, count as hallucinated column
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

    logger.info(f"Updating run {run_num} with final counts and committing transaction.")

    logger.info("Description generation process completed successfully.")
    with open(f'./src/generated_descriptions/descr_config_id_{id}_run_{run_num}.json', 'w') as f:
        json.dump(json_schema, f, indent=2)
        logger.info("JSON schema with descriptions written to disk.")
    r = {run_num: json_schema}
    return r


def generate_embeddings(embedding_config: EmbeddingConfig) -> dict:
    # 1. Define the embedding function
    # This will download and use the 'all-MiniLM-L6-v2' model
    model_name = embedding_config.model_name
    config_id = embedding_config.config_id
    run = embedding_config.run
    json_schema_name = f"descr_config_id_{config_id}_run_{run}.json"
    sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=model_name,
        normalize_embeddings=True
    )

    collection_name = "description_emebddings"
    logger.info(f"Recreating ChromaDB collection: '{collection_name}'...")

    try:
        # First, try to delete the collection if it already exists.
        chroma_client.delete_collection(name=collection_name)
        logger.info(f"Successfully deleted existing collection: '{collection_name}'.")
    except Exception:
        # This is expected if the collection doesn't exist on the first run.
        # We can safely ignore this error.
        logger.info(f"Collection '{collection_name}' did not exist, so no deletion was needed.")

    # Now, create a new, empty collection with the same name.
    collection = chroma_client.create_collection(
         name=collection_name,
         embedding_function=sentence_transformer_ef,
         configuration=chroma_db_config)
    #currently use default embedding function
    documents, metadatas, ids = process_json_schema(json_schema_name)
    # not specifying embedding function means default embedding function is used
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )
    return {"message": "success"}

def get_sql_gen_prompts(db: Session):
    query = select(SQLGenPrompt)
    rows = db.execute(query).scalars().all()
    result = {}
    for row in rows:
        logger.info(f"Prompt ID: {row.id}")
        result[row.id] = row.prompt
    return result

def process_sql_gen_config(config: SQLGenerationConfig, db: Session) -> int:
    logger.info("Processing SQL generation configuration...")
    #extract individual components from config
    model_params = config.model_params
    model_name = config.model_name
    prompt_id = config.prompt_id
    #Check if an existing config with the same values exist which is done in several steps:
    #1. Check if the model params exist. If not, create it.
    model_params_id,new_model_params = metrics_collector.get_or_create_model_params(
        db=db,
        model_params= model_params.model_dump()
    )
    logger.info(f"Model params ID: {model_params_id}, New: {new_model_params}")
    #2. Check if the LLM exists. If not, create it.
    llm_id = metrics_collector.get_or_create_llm(
        db=db,
        model_name=model_name
    )
    logger.info(f"LLM ID: {llm_id}")
    #3. The prompt always exists as it is selected from existing prompts.
    #4. Check if the SQL generation configuration exists. If not, create it.
    sql_gen_config_id = metrics_collector.get_or_create_sql_gen_config(
        db=db,
        prompt_id=prompt_id,
        llm_id=llm_id,
        model_params_id=model_params_id
    )
    return sql_gen_config_id

def get_predefined_questions(db: Session) -> Dict[int,str]:
    query = select(NLQ)
    rows = db.execute(query).scalars().all()
    result = {}
    for row in rows:
        logger.info(f"Question ID: {row.id}")
        logger.info(f"Question Query: {row.query}")
        result[row.id] = row.query
    return result

def fetch_embeddings(question: str) ->  Dict:
    collection_name = "description_emebddings"
    try:
        collection = chroma_client.get_collection(name=collection_name)
        query_result = collection.query(query_texts=[question], n_results=15) #TODO: configure n_results

        logger.info(f"Successfully fetched collection: '{collection_name}'.")
        return query_result
    except Exception as e:
        logger.error(f"Error fetching collection '{collection_name}': {e}")
        raise e
    
def choose_best_embeddings(results: Dict, question: str) -> Dict:
    # currently does nothing but will be expanded in the future
    return results

def generate_sql(results: Dict, sql_gen_config_id: int,question: str, db: Session) -> str:
    # 1. Retrieve the SQLGenConfig from the database using the provided ID.
    query = select(SQLGenConfig).where(SQLGenConfig.id == sql_gen_config_id)
    config_object = db.execute(query).scalar_one_or_none()
    if config_object is None:
        logger.error(f"No SQLGenConfig found with ID {sql_gen_config_id}")
        raise ValueError(f"No SQLGenConfig found with ID {sql_gen_config_id}")
    
    model_name = config_object.llm.model_name
    model_params = config_object.model_parameters.to_dict()
    SQL_GEN_PROMPT = config_object.prompt.prompt
    logger.info(f"Using SQL Gen prompt ID {config_object.prompt_id}: {SQL_GEN_PROMPT}")

    prompt = Template(SQL_GEN_PROMPT).substitute(QUERY=question,TOP_MATCH="Test")
    logger.info(f"Final SQL generation prompt: {prompt}")
    payload={
        "model": model_name,
        "prompt": prompt,
        "stream": False,
        "options":model_params
    }
    logger.info(f"Sending request to LLM with payload: {payload}")
    try:
        response = requests.post(
            "http://ollama:11434/api/generate",
            json=payload,
            timeout=120
        )
        logger.info(f"Ollama response status code: {response.status_code}")
        logger.info(f"Ollama raw response body: {response.text}")
        response.raise_for_status()
        logger.debug(response.text)
        sql = response.json().get("response", "{}")
    except Exception as e:
            logger.error(f"API request failed: {e}")
            return ""
            
    return sql

def query_db(sql: str):
    with target_connection_pool.get_db_connection() as conn:
        try:
            cs = conn.cursor()
            cs.execute(sql)
            results = cs.fetchall()
            logger
            # Create a pandas dataframe from the results
            df = pd.DataFrame(results, columns=[desc[0] for desc in cs.description])
            cs.close()
            d = df.to_dict(orient='records')
            logger.info(type(d))
            logger.info(f"Query results: {d}")
            return d 
        except psycopg2.Error as e:
            conn.rollback()
            logger.error(f"Database query failed: {e}")
            raise e
        except Exception as e:
            conn.rollback()
            logger.error(f"Unexpected error during database query: {e}")
            raise e

#----------------------------------Helpers-----------------------------------------------------------------
#These are helper functions that are not directly called by the API endpoints but are used by the main functions above.
def process_json_schema(json_schema_name: str):
    """Processes the JSON schema to extract documents, metadatas, and ids for embedding."""
    path_to_json_schema = f"./src/generated_descriptions/{json_schema_name}"
    logger.info(f"Processing JSON schema from: {path_to_json_schema}")
    with open(path_to_json_schema) as f:
        schema = json.load(f)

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
    with open("./src/generated_descriptions/processed_json_schema.json", "w") as f:
        json.dump(output_data, f, indent=2)
    logger.info("Processed JSON schema stored successfully.")
    
    return documents, metadatas, ids



   