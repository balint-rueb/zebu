
from fastapi import APIRouter, Depends, Body, Response, status, Query
from sqlalchemy.orm import Session
from db_engine import get_db
from repositories import metrics_collector
from chroma_db_client import chroma_client
from api.service import get_description_generation_prompts as gdgp
from api.service import get_description_generation_methods as gdgm
from api.service import get_sql_gen_prompts as gsgp
from api.service import get_predefined_questions as get_questions

from api.service import process_description_gen_config,check_runs, process_sql_gen_config, fetch_embeddings, choose_best_embeddings, generate_sql, query_db
from api.service import generate_descriptions as gen_descr
from api.service import generate_embeddings as gen_embeddings

from api.pydantic_models import DescriptionGenConfig, EmbeddingConfig, SQLGenerationConfig, UserQuestion

from typing import Annotated

import logging
logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/llms/{model_name}")
def create_llm_endpoint(model_name: str, db: Session = Depends(get_db)):
    """
    Endpoint to create or get an LLM.
    FastAPI provides the 'db' session automatically.
    """
    # Use the shared metrics_collector instance, passing in the session
    llm_id = metrics_collector.get_or_create_llm(db=db, model_name=model_name)
    return {"message": "LLM created or found", "llm_id": llm_id}

@router.get("/search")
def search_chroma(query: str):
    """
    Endpoint to perform a search with the shared ChromaDB client.
    """
    # The chroma_client is directly available and ready to use
    collection = chroma_client.get_or_create_collection("my_collection")
    results = collection.query(query_texts=[query], n_results=5)
    return results

@router.get("/available-models",tags=["test"])
def get_available_models():
    return [{"test":"test"}]


@router.get("/test",tags=["test"])
def test_api():
    return "API is alive"

@router.get("/descr-gen-prompts")
def get_description_generation_prompts(db: Session = Depends(get_db),method_id:int |None = Query(None)):
    return gdgp(db, method_id) 

@router.get("/descr-gen-methods")
def get_description_generation_methods(db: Session = Depends(get_db)):
    return gdgm(db) 

@router.post("/submit-description-gen-config")
def submit_description_gen_config(config: DescriptionGenConfig, db: Session = Depends(get_db)):
    logger.info(f"Received description generation config: {config}")
    id = process_description_gen_config(config, db)

    db.commit()  # Commit the transaction to save changes
    return {"description_generation_config_id": id}  

#FastAPI uses type hints to convert string URL variables to what you type hint, pretty neat
@router.get("/check-descr-run/{id}")
def check_descr_run(id: int, db: Session = Depends(get_db))-> dict:
    logger.info("Checking for existing description generation runs...")
    return check_runs(id,db)


@router.post("/generate-descriptions")
def generate_descriptions(id: Annotated[int, Body(embed=True)], response: Response, db: Session = Depends(get_db)):
    try:
        r = gen_descr(id,db)
        db.commit()
        return r
    except ValueError as ve:
        logger.error(f"ValueError: {ve}")
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"error": str(ve)}
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return {"error": "An unexpected error occurred."}
    

@router.post("/generate-embeddings")
def generate_embeddings(embedding_config: EmbeddingConfig, response: Response):
    try:
        r = gen_embeddings(embedding_config)
        return r
    except ValueError as ve:
        logger.error(f"ValueError: {ve}")
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"error": str(ve)}
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return {"error": "An unexpected error occurred."}
    
@router.post("/submit-sql-gen-config")
def submit_sql_gen_config(config: SQLGenerationConfig, db: Session = Depends(get_db)):
    logger.info(f"Received SQL generation config: {config}")
    id = process_sql_gen_config(config, db)
    logger.info(f"Type of id: {type(id)}")
    logger.info(f"Processed SQL generation config with ID: {id}")
    db.commit()  # Commit the transaction to save changes
    return {"sql_gen_config_id": id}

@router.get("/sql-gen-prompts")
def get_sql_gen_prompts(db: Session = Depends(get_db)):
    logger.info(f"Fetching SQL generation prompts")
    return gsgp(db)

@router.get("/predefined-quetions")
def get_predefined_questions(db: Session = Depends(get_db)):
    logger.info(f"Fetching predefined questions")
    return get_questions(db)

@router.post("/submit-user-question")
def submit_user_question(body: UserQuestion, db: Session = Depends(get_db)):
    question = body.question
    sql_gen_config_id = body.sql_gen_config_id
    logger.info(f"Received user question: {question} with SQL Gen Config ID: {sql_gen_config_id}")
    # 1. fetch best fitting embeddings from ChromaDB
    result = fetch_embeddings(question)
    logger.info(f"Fetched embeddings result: {result}")
    # 2. from the top n most similar embeddings, choose a subset that best fit the question
    result = choose_best_embeddings(result, question)
    logger.info(f"Chosen best embeddings result: {result}")
    sql = generate_sql(result, sql_gen_config_id,question, db)
    logger.info(f"Generated SQL: {sql}")
    # 3. execute the SQL against the DB and return the results
    result = query_db(sql)
    logger.info(f"Query DB result: {result}")
    # 2. use the embeddings to generate an answer with the LLM
    answer = f"This is a placeholder answer for the question: '{question}'"
    return {"answer": result[0], "sql": sql}

@router.post("/fetch-embeddings")
def fetch_embeddings_endpoint(body: UserQuestion):
    question = body.question
    logger.info(f"Fetching embeddings for question: {question}")
    result = fetch_embeddings(question)
    logger.info(f"Fetched embeddings result: {result}")
    if result:
        return result