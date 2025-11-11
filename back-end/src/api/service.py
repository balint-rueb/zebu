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

#import description generation methods
from api.description_generation.description_generator_factory import GeneratorType, DescriptionGeneratorFactory, description_generator_factory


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

def get_description_generation_prompts(
    db: Session, 
    method_id: int | None  # Accepting None is crucial
):
    """
    Fetches description generation prompts.
    - If method_id is provided, it filters by that method.
    - If method_id is None, it returns ALL prompts.
    """
    
    # 1. Start with the base query to select all prompts
    query = select(DescriptionGenerationPrompt)

    # 2. Conditionally add the filter if method_id is NOT None
    if method_id is not None:
        logger.info(f"Fetching prompts for method_id: {method_id}")
        query = (
            query
            .join(DescriptionGenerationPrompt.description_generation_methods)
            .where(DescriptionGenerationMethod.id == method_id)
        )
    else:
        logger.info("No method_id provided, fetching all prompts.")
    
    # 3. Execute the query (which is either filtered or unfiltered)
    # Using .unique() is good practice when using joins,
    # even though scalars() often handles it.
    rows = db.execute(query).scalars().unique().all()
    
    # 4. Build the result dictionary {id: prompt_text}
    result = {row.id: row.prompt for row in rows}
        
    return result

def get_description_generation_methods(db: Session):
    query = select(DescriptionGenerationMethod)
    rows = db.execute(query).scalars().all()
    
    result = [] 
    
    logger.info("Fetching description generation methods")
    for row in rows:
        logger.info(f"Method ID: {row.id}, Name: {row.method_name}")

        # Append a dictionary with all the required fields
        result.append({
            "id": row.id,
            "name": row.method_name, # Aliasing 'method_name' to 'name'
            "description": row.description
        })
        
    # Return the list of dictionaries
    return result
    

def process_description_gen_config(config: DescriptionGenConfig, db: Session) -> int:
    logger.info("Processing description generation configuration...")
    #extract individual components from config
    hw_info = config.hardware_info
    model_params = config.model_params
    model_name = config.model_name
    prompt_id = config.prompt_id
    description_generation_method_id = config.description_generation_method_id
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
        model_params_id=model_params_id,
        description_generation_method_id=description_generation_method_id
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

    # --- 1. SETUP PHASE ---
    logger.info("Starting description generation process...")

    json_schema = {}
    with open("./src/json_schema.json") as f:
        json_schema = json.load(f)

    # 1. Retrieve the DescriptionGenConfig from the database using the provided ID.
    query = select(DescriptionGenerationConfig).where(DescriptionGenerationConfig.id == id)
    
    config_object = db.execute(query).scalar_one_or_none()
    
    if config_object is None:
        logger.error(f"No DescriptionGenConfig found with ID {id}")
        raise ValueError(f"No DescriptionGenConfig found with ID {id}")
    
   # 2. Create the DescriptionRun record (needed by every generation method) with initial counts of 0.
    run = DescriptionRun(description_generation_config_id=id)
    db.add(run)
    
    # VERY IMPORTANT: Flush the session to send the INSERT to the DB and get the new ID.
    # This does NOT commit the transaction yet.
    db.flush()
    logger.info(f"Created new DescriptionRun with temporary ID: {run.id}")
    logger.info(f"Run number: {run.run}")


    # 3. Use the factory to create the appropriate generator.
    try:
        # Get the generation method ID from the config
        generator_method_id = config_object.description_generation_method_id
    
        generator = description_generator_factory.create_generator(
            generator_method_id=generator_method_id,
            config=config_object
        )
        logger.info(f"Using generator: {type(generator).__name__}")

    except ValueError as e:
        logger.error(f"Failed to create generator: {e}")
        raise

    # --- 2. GENERATION PHASE --- 
    json_schema,run = generator.generate(json_schema=json_schema, db_session=db, run=run)
    json_schema["description_run_id"] = run.id

    # --- 3. FINALIZATION PHASE ---
    logger.info(f"Final hallucinated columns detected: {run.hallucinated_columns}")
    logger.info(f"Final hallucinated tables detected: {run.hallucinated_tables}")
    logger.info(f"Updating run {run.run} with final counts and committing transaction.")

    logger.info("Description generation process completed successfully.")
    with open(f'./src/generated_descriptions/descr_config_id_{id}_run_{run.run}.json', 'w') as f:
        json.dump(json_schema, f, indent=2)
        logger.info("JSON schema with descriptions written to disk.")
    r = {run.run: json_schema}
    return r


def generate_embeddings(embedding_config: EmbeddingConfig, db: Session) -> dict:
    # 1. Define the embedding function
    # This will download and use the 'all-MiniLM-L6-v2' model
    model_name = embedding_config.model_name
    config_id = embedding_config.config_id
    run = embedding_config.run
    json_schema_name = f"descr_config_id_{config_id}_run_{run}.json"
    path_to_json_schema = f"./src/generated_descriptions/{json_schema_name}"
    logger.info(f"Processing JSON schema from: {path_to_json_schema}")
    with open(path_to_json_schema) as f:
        json_schema = json.load(f)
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
    documents, metadatas, ids = embed_descriptions(json_schema,db)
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

def fetch_embeddings(question: str, question_id: int, db: Session) -> Dict:
    """
    Queries Chroma for the top 15 embeddings and saves just those
    similarity scores to the database.
    """
    collection_name = "description_emebddings"
    n_results_to_log = 15  # assume most interesting data will be in top 15 most similar embeddings
    
    try:
        # --- 1. Get the Active Run ID ---
        active_run_record = db.query(ActiveDescriptionRun).first()
        if not active_run_record:
            logger.error("No active_schema_run set in the database.")
            raise Exception("Application is not configured with an active schema run.")
        
        active_run_id = active_run_record.description_run_id
        
        # --- 2. Query Chroma ---
        collection = chroma_client.get_collection(name=collection_name)
        
        # --- MODIFICATION: Only fetch the top N results ---
        query_result = collection.query(
            query_texts=[question], 
            n_results=n_results_to_log
        )

        logger.info(f"Successfully fetched top {n_results_to_log} embeddings.")

        # --- 3. Process and Save Scores (This is now fast) ---
        new_table_scores = []
        new_column_scores = []
        sim_metric_id = 1 

        ids_list = query_result.get('ids', [[]])[0]
        docs_list = query_result.get('documents', [[]])[0]
        meta_list = query_result.get('metadatas', [[]])[0]
        dist_list = query_result.get('distances', [[]])[0]

        for doc, meta, dist in zip(docs_list, meta_list, dist_list):
            
            score = 1.0 - dist # Assuming cosine distance

            common_data = {
                "description_run_id": active_run_id,
                "embedding_text": doc,
                "score": score,
                "sim_metric_id": sim_metric_id,
                "nlq_id": question_id 
            }

            if meta.get("type") == "table":
                new_table_scores.append(TableSimScore(
                    **common_data,
                    table_description_id=meta.get("description_id")
                ))
            elif meta.get("type") == "column":
                new_column_scores.append(ColumnSimScore(
                    **common_data,
                    column_description_id=meta.get("description_id")
                ))

        # --- 4. Commit to DB (This is now fast) ---
        if new_table_scores:
            db.add_all(new_table_scores)
        if new_column_scores:
            db.add_all(new_column_scores)
            
        db.commit()
        
        logger.info(f"Saved {len(new_table_scores)} table scores and {len(new_column_scores)} column scores for NLQ ID {question_id}.")

        # --- 5. Return the original Chroma result (which contains 15 items) ---
        return query_result
        
    except Exception as e:
        logger.error(f"Error in fetch_embeddings for NLQ ID {question_id}: {e}")
        db.rollback() 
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

    top_match_string = format_embeddings_for_prompt(results)
    
    # 3. Substitute all variables into the prompt
    prompt_template = Template(SQL_GEN_PROMPT)
    prompt = prompt_template.substitute(
        QUERY=question,
        TOP_MATCH=top_match_string
    )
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
def embed_descriptions(json_schema: json, db: Session):
    """
    Processes the JSON schema to extract rich documents for embedding
    and metadata that includes the necessary description_ids.
    """

    documents = []
    metadatas = []
    ids = []

    # Pop the run_id out of the dictionary.
    # It's now stored in the variable, and json_schema only contains tables.
    description_run_id = json_schema.pop("description_run_id", None)
    if not description_run_id:
        logger.error("No 'description_run_id' found in the JSON schema. Cannot set active run.")
        # This is critical. You should probably stop.
        raise ValueError("Missing 'description_run_id' in JSON payload.")
    
    try:
        # Find the current active run (there should only be one)
        active_run = db.query(ActiveDescriptionRun).first()
        
        if active_run:
            # If one exists, update it
            logger.info(f"Updating active schema run from {active_run.description_run_id} to {description_run_id}.")
            active_run.description_run_id = description_run_id
            active_run.activated_at = datetime.now(timezone.utc)
        else:
            # If none exists, create it
            logger.info(f"Setting initial active schema run to {description_run_id}.")
            active_run = ActiveDescriptionRun(description_run_id=description_run_id)
            db.add(active_run)
            
        db.commit()
        logger.info(f"Successfully set active description_run_id to {description_run_id}.")
        
    except Exception as e:
        logger.error(f"Failed to set active schema run: {e}")
        db.rollback()  # Roll back the transaction on failure
        raise e  # Re-raise the exception to stop the process
    
    
    for table_name, table_data in json_schema.items():
        # --- Richer Table Document ---
        table_desc = table_data.get('description', 'No description available.')
        # More natural phrasing for the embedding
        doc = f"Table name: {table_name}. Description: {table_desc}"
        
        documents.append(doc)
        ids.append(f"{table_name}")
        metadatas.append({
             "type": "table",
             "table_name": table_name,
             # The essential fix from Approach 1
             "description_id": table_data.get("description_id") 
        })
        
        for col_name, col_data in table_data["columns"].items():
            # --- Richer Column Document ---
            col_desc = col_data.get('description', 'No description available.')
            col_type = col_data.get('type', 'unknown type')
            
            # Properly handle the foreign_key dictionary
            fk_data = col_data.get('foreign_key')
            fk_str = ""
            if fk_data:
                fk_table = fk_data.get('table')
                fk_col = fk_data.get('column')
                fk_str = f" This column is a foreign key referencing the '{fk_col}' column in the '{fk_table}' table."

            # Create a more natural, info-rich document for embedding
            doc = (
                f"Table: {table_name}. Column name: {col_name}. "
                f"Data type: {col_type}. Description: {col_desc}.{fk_str}"
            )
            
            documents.append(doc)
            ids.append(f"{table_name}_{col_name}")
            metadatas.append({
                 "type": "column",
                 "table_name": table_name,
                 "column_name": col_name,
                 # The essential fix from Approach 1
                 "description_id": col_data.get("description_id")
            })

    # Save to file for inspection
    logger.info("Storing processed json schema...")
    output_data = {"documents": documents, "metadatas": metadatas, "ids": ids}
    
    with open("./src/generated_descriptions/processed_json_schema.json", "w") as f:
        json.dump(output_data, f, indent=2)
    logger.info("Processed JSON schema stored successfully.")
    
    return documents, metadatas, ids


def format_embeddings_for_prompt(results: Dict) -> str:
    """
    Takes the 'results' dictionary from Chroma and formats the
    documents into a single string for the LLM prompt.
    """
    try:
        # Chroma returns a list of lists, one for each query. We only sent one.
        docs_list = results.get('documents', [[]])[0]
        
        if not docs_list:
            logger.warning("No documents found in embedding results. Prompt will be empty.")
            return "No schema information found."
            
        # The documents are already in a human-readable format, e.g.:
        # "Table name: my_table. Description: ..."
        # "Table: my_table. Column name: my_col. Data type: ..."
        #
        # We just need to join them together.
        
        schema_string = "\n".join(docs_list)
        return schema_string
        
    except Exception as e:
        logger.error(f"Error formatting embeddings for prompt: {e}")
        return "Error processing schema."


   