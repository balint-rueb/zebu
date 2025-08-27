# src/app_logic.py
# This file contains the logic for the Streamlit app, including generating SQL queries from natural language
import logging
import json
from utils.env import LLM
import requests

from prompts_and_queries.sql_gen_prompts import SQL_GEN_PROMPT

from metrics_db.models import TargetTable, TargetColumn, TableDescription, ColumnDescription, NLQ
from repositories import metrics_collector

from string import Template

from sqlalchemy import select
from sqlalchemy.orm import Session

from metrics_db.models import *

from api.pydantic_models import DescriptionGenConfig

from repositories import metrics_collector

# Set up logging
logging.basicConfig(level=logging.INFO)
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
    
                        
def generate_sql(query,collection,metrics_collector,nlq_id,sim_metric_id,selection_process_id):
    results = collection.query(
        query_texts=[query],
        n_results=10, #large number to store most results
        include=["documents", "metadatas", "distances"]
    )
    #To-Do: collect similarity scores
    collect_similarity_metrics(metrics_collector,results,nlq_id,sim_metric_id)
    
    for doc, metadata, distance in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f"Match: {doc}")
        print(f"Metadata: {metadata}")
        print(f"Distance: {distance:.4f}")
        print(f"Similarity Score: {1 - distance:.4f}\n")
    
    top_match = select_top_match(results,selection_process_id)
    prompt = Template(SQL_GEN_PROMPT).substitute(QUERY=query, TOP_MATCH=top_match)
    
    response = requests.post(
        "http://ollama:11434/api/generate",
        json={"model": LLM, "prompt": prompt, "stream": True},
    )
    response.raise_for_status() # Check for HTTP errors

    for line in response.iter_lines():
        if line:
            data = json.loads(line.decode("utf-8"))
            yield data.get("response", "")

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

def get_descr_gen_prompts(db: Session):
    query = select(DescrGenPrompt)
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
        model_name=config.model_name
    )
    #4. The prompt always exists as it is selected from existing prompts.
    #5. Check if the description generation configuration exists. If not, create it.
    descr_gen_config_id = metrics_collector.get_or_create_descr_gen_config(
        db=db,
        hw_id=hw_id,
        prompt_id=prompt_id,
        llm_id=llm_id,
        model_params_id=model_params_id
    )
    return descr_gen_config_id

    