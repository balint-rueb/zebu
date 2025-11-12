
from fastapi import APIRouter, Depends, Body, Response, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from db_engine import get_db
from repositories import metrics_collector
from chroma_db_client import chroma_client
from api.service import get_description_generation_prompts as gdgp
from api.service import get_description_generation_methods as gdgm
from api.service import get_sql_gen_prompts as gsgp
from api.service import get_predefined_questions as get_questions

from api.service import process_description_gen_config,check_runs, process_sql_gen_config, fetch_embeddings, choose_best_embeddings, generate_sql, query_db, log_all_similarity_scores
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
def generate_embeddings(embedding_config: EmbeddingConfig, response: Response, db: Session = Depends(get_db)):
    try:
        r = gen_embeddings(embedding_config,db)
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

def submit_user_question(
    body: UserQuestion, 
    background_tasks: BackgroundTasks, # <-- Inject BackgroundTasks
    db: Session = Depends(get_db)
):
    question = body.question
    sql_gen_config_id = body.sql_gen_config_id
    question_id = body.question_id
    
    logger.info(f"Received user question: {question} with SQL Gen Config ID: {sql_gen_config_id}")
    
    # --- STEP 1: (FAST) Fetch context for the LLM ---
    # This now runs the two-query (table + column) strategy
    result = fetch_embeddings(question, question_id)
    logger.info(f"Fetched hybrid embeddings result: {result.get('documents')}")
    
    # --- STEP 2: (FAST) Choose best (or just pass-through) ---
    result = choose_best_embeddings(result, question)
    
    # --- STEP 3: (FAST) Generate SQL ---
    sql = generate_sql(result, sql_gen_config_id, question, db)
    logger.info(f"Generated SQL: {sql}")
    
    # --- STEP 4: (FAST) Execute SQL ---
    db_query_result = query_db(sql)
    
    # --- STEP 5: (SLOW) Schedule background task ---
    # This runs *after* the response is sent.
    background_tasks.add_task(
        log_all_similarity_scores, 
        question=question, 
        question_id=question_id
    )
    
    # --- STEP 6: (FAST) Return response to user ---
    logger.info(f"Returning response for NLQ {question_id}. Logging all scores in background.")
    return {"answer": db_query_result[0], "sql": sql}