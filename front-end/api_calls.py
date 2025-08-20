# api_calls.py

import httpx
from nicegui import ui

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
            print(response.json())  # Debugging line to see the response structure
            return response.json().get("models", [])
    except httpx.RequestError as e:
        ui.notify(f"Error fetching available models: {e}", color='negative')
        # Return an empty list on error so the UI can handle it gracefully
        return []