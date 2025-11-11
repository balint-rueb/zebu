# api_calls.py

import httpx
from nicegui import ui,app
import logging
from typing import Dict, Any, Optional

# Set up logging
logger = logging.getLogger(__name__)

async def get_hardware_info():
    """Fetches hardware limits from the backend API."""
    # Replace with your actual backend URL
    url = "http://ollama:9090/hardware-info" 
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
            return response.json()
    except httpx.RequestError as e:
        ui.notify(f"Error fetching hardware limits: {e}", color='negative')
        # Return a default/error state so the UI doesn't crash
        return {
            "cpu_architecture": "N/A",
            "cpu_cores": "N/A",
            "cpu_type": "N/A",
            "physical_ram_mb": "N/A"
        }
    


async def get_available_models():
    """Fetches available models from the backend API."""
    # Replace with your actual backend URL
    url = "http://ollama:11434/api/tags"
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            response.raise_for_status()
            #print(response.json())  # Debugging line to see the response structure
            return response.json().get("models", [])
    except httpx.RequestError as e:
        ui.notify(f"Error fetching available models: {e}", color='negative')
        # Return an empty list on error so the UI can handle it gracefully
        return []
    
async def submit_description_generation_config():
    """Handles the submission of the configuration."""
    url = "http://back-end:8000/api/submit-description-gen-config"
    
    required_keys = [
        'cpu_type', 'cpu_architecture', 'cpu_cores', 'total_physical_ram_mb',
        'temperature', 'top_p', 'top_k', 'min_p', 'tfs_z', 'mirostat', 
        'mirostat_tau', 'mirostat_eta', 'repeat_penalty', 'repeat_last_n', 
        'num_predict', 'num_ctx', 'seed', 'stop', 'model_name', 'selected_prompt_id'
    ]

    for key in required_keys:
        if app.storage.client.get(key) is None:
            error_msg = f"Configuration is incomplete. Missing value for: '{key}'"
            logger.error(error_msg)
            ui.notify(error_msg, color='negative')
            return -2 # Return -2 for missing values

    hardware_info = {
        "cpu_type": app.storage.client.get('cpu_type'),
        "cpu_architecture": app.storage.client.get('cpu_architecture'),
        "cpu_cores": app.storage.client.get('cpu_cores'),
        "physical_ram_mb": app.storage.client.get('total_physical_ram_mb')
    }
    model_params = {
        "temperature": app.storage.client.get('temperature'),
        "top_p": app.storage.client.get('top_p'),
        "top_k": app.storage.client.get('top_k'),
        "min_p": app.storage.client.get('min_p'),
        "tfs_z": app.storage.client.get('tfs_z'),
        "mirostat": app.storage.client.get('mirostat'),
        "mirostat_tau": app.storage.client.get('mirostat_tau'),
        "mirostat_eta": app.storage.client.get('mirostat_eta'), 
        "repeat_penalty": app.storage.client.get('repeat_penalty'),
        "repeat_last_n": app.storage.client.get('repeat_last_n'),
        "num_predict": app.storage.client.get('num_predict'),
        "num_ctx": app.storage.client.get('num_ctx'),
        "seed": app.storage.client.get('seed'),
        "stop" : app.storage.client.get('stop')
    }
    description_generation_config = {
        "model_name":  app.storage.client.get('model_name'),
        "prompt_id": app.storage.client.get('selected_prompt_id'),
        "hardware_info": hardware_info,
        "model_params": model_params,
        "description_generation_method_id": app.storage.client.get('description_generation_method_id')
    }
    logger.info(f"Submitting description generation config: {description_generation_config}")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=description_generation_config,timeout=10.0)
            response.raise_for_status()
            return response.json().get("description_generation_config_id", -1)
    except httpx.RequestError as e:
        ui.notify(f"Error submitting descr config: {e}", color='negative')
        return -1
    ui.notify("Configuration submitted!", color='positive')

async def pull_model(model_name: str) -> dict:
    OLLAMA_API_URL = "http://ollama:11434/api/pull" 
    """
    Sends a request to the Ollama server to pull a model.
    The stream is disabled for a single JSON response.
    """
    payload = {
        "name": model_name,
        "stream": False
    }
    try:
        async with httpx.AsyncClient(timeout=None) as client: # Timeout=None for long downloads
            response = await client.post(OLLAMA_API_URL, json=payload)
            #response.raise_for_status() 
            return response.json()
    except httpx.RequestError as e:
        return {"error": f"API request failed: {e}"}
    except Exception as e:
        return {"error": f"An unexpected error occurred: {e}"}
    
#will return either an empty JSON for no existing runs or will return 
async def check_for_descr_run(id: int):
    logger.info(f"Checking for description run with config id: {id}")
    url = f"http://back-end:8000/api/check-descr-run/{id}"

    try:
        async with httpx.AsyncClient(timeout=None) as client: # Timeout=None for long downloads
            response = await client.get(url)
            #response.raise_for_status() 
            r = response.json()
            logger.info(f"Desription runs: {r}")
            return r
    except httpx.RequestError as e:
        logger.info(e)
        return {"error": f"API request failed: {e}"}
    except Exception as e:
        logger.info(e)
        return {"error": f"An unexpected error occurred: {e}"}
    

async def generate_descriptions(config_id: int) -> dict:
    logger.info(f"Generating descriptions for conifg id {id}")
    url = f"http://back-end:8000/api/generate-descriptions"
    try:
        async with httpx.AsyncClient(timeout=None) as client: # Timeout=None for long downloads
            payload = {"id": config_id}
            response = await client.post(url,json=payload)
            #response.raise_for_status() 
            r = response.json()
            logger.info(f"Generated description: {r}")
            return r
    except httpx.RequestError as e:
        logger.info(e)
        return {"error": f"API request failed: {e}"}
    except Exception as e:
        logger.info(e)
        return {"error": f"An unexpected error occurred: {e}"}
    
async def generate_embeddings(model_name: str, config_id: int, run: int) -> dict:
    print("trigger reload")
    """
    Generates embeddings by calling the backend.
    
    Returns:
        A dictionary with the result on success.
        
    Raises:
        Exception: If the API call fails due to connection issues,
                   a server-side error (like 404 or 500), or other problems.
    """
    logger.info(f"Generating embeddings using model {model_name}")
    url = "http://back-end:8000/api/generate-embeddings"
    payload = {"model_name": model_name,"config_id": config_id,"run": run}

    try:
        # Use a longer timeout for potentially slow model loading on the backend
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(url, json=payload)
            
            # This is the key change: It will automatically raise an HTTPStatusError
            # for 4xx (e.g., 404 model not found) and 5xx (server error) responses.
            response.raise_for_status() 
            
            r = response.json()
            logger.info(f"Successfully generated embeddings.")
            return r
            
    # Catch specific network/connection errors
    except httpx.RequestError as e:
        error_message = f"API connection failed: {e}"
        logger.error(error_message)
        raise Exception(error_message) from e
        
    # Catch errors from raise_for_status() (e.g., 404, 500)
    except httpx.HTTPStatusError as e:
        # Try to get a more specific error from the backend response
        server_error = e.response.json().get('detail', e.response.text)
        error_message = f"Backend error: {server_error}"
        logger.error(error_message)
        raise Exception(error_message) from e
    

async def submit_sql_gen_config():
    """Handles the submission of the SQL generation configuration."""
    url = "http://back-end:8000/api/submit-sql-gen-config"
    
    required_keys = [
        'temperature', 'top_p', 'top_k', 'min_p', 'tfs_z', 'mirostat', 
        'mirostat_tau', 'mirostat_eta', 'repeat_penalty', 'repeat_last_n', 
        'num_predict', 'num_ctx', 'seed', 'stop', 'model_name', 'selected_sql_prompt_id' # IMPORTANT: new storage key
    ]

    for key in required_keys:
        if app.storage.client.get(key) is None:
            error_msg = f"Configuration is incomplete. Missing value for: '{key}'"
            logger.error(error_msg)
            ui.notify(error_msg, color='negative')
            return -2 # Return -2 for missing values

    model_params = {
        "temperature": app.storage.client.get('temperature'),
        "top_p": app.storage.client.get('top_p'),
        "top_k": app.storage.client.get('top_k'),
        "min_p": app.storage.client.get('min_p'),
        "tfs_z": app.storage.client.get('tfs_z'),
        "mirostat": app.storage.client.get('mirostat'),
        "mirostat_tau": app.storage.client.get('mirostat_tau'),
        "mirostat_eta": app.storage.client.get('mirostat_eta'), 
        "repeat_penalty": app.storage.client.get('repeat_penalty'),
        "repeat_last_n": app.storage.client.get('repeat_last_n'),
        "num_predict": app.storage.client.get('num_predict'),
        "num_ctx": app.storage.client.get('num_ctx'),
        "seed": app.storage.client.get('seed'),
        "stop" : app.storage.client.get('stop')
    }
    sql_gen_config = {
        "model_name":  app.storage.client.get('model_name'),
        "prompt_id": app.storage.client.get('selected_sql_prompt_id'), # IMPORTANT: new storage key
        "model_params": model_params
    }
    logger.info(f"Submitting SQL generation config: {sql_gen_config}")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=sql_gen_config,timeout=10.0)
            response.raise_for_status()
            return response.json().get("sql_gen_config_id", -1) # IMPORTANT: new return key
    except httpx.RequestError as e:
        ui.notify(f"Error submitting SQL config: {e}", color='negative')
        return -1
    ui.notify("Configuration submitted!", color='positive')

async def fetch_questions()->Dict[int,str]:
    url = "http://back-end:8000/api/predefined-quetions"
    logger.info(f"Fetching predefined questions")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            logger.info(f"Fetched questions: {response.json()}")
            return response.json() 
    except httpx.RequestError as e:
        ui.notify(f"Error submitting SQL config: {e}", color='negative')
        return {}
    ui.notify("Configuration submitted!", color='positive')

async def submit_user_question(
    question: str, 
    sql_gen_config_id: int, 
    question_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Submits a user's question to the backend API.
    
    Includes the question_id as an integer or null.
    """
    url = "http://back-end:8000/api/submit-user-question"
    
    # We now always include question_id.
    # When question_id is None, httpx will serialize it to `null` in JSON.
    payload = {
        "question": question,
        "sql_gen_config_id": sql_gen_config_id,
        "question_id": question_id
    }

    logger.info(f"Submitting user question payload: {payload}")
    
    try:
        async with httpx.AsyncClient() as client:
            # Set a reasonable timeout (e.g., 30 seconds)
            response = await client.post(url, json=payload, timeout=30.0)
            response.raise_for_status()  # Raises HTTPError for 4xx/5xx
            
            r = response.json()
            logger.info(f"Received answer: {r}")
            return r
            
    except httpx.HTTPStatusError as e:
        logger.error(f"API request failed with status {e.response.status_code}: {e.response.text}")
        return {"error": f"API Error: {e.response.status_code}", "details": e.response.text}
    except httpx.RequestError as e:
        logger.error(f"API request failed: {e}")
        return {"error": f"API Request Failed: {e}"}
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}", exc_info=True)
        return {"error": f"An unexpected error occurred: {e}"}