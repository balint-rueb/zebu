import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from db_engine import engine  # Import the engine for lifecycle management
from api.router import router # Import the main API router
import logging
from startup import run_startup_tasks

#set log config for all loggers
logging.basicConfig(level=logging.INFO)
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages application startup and shutdown events.
    """
    print("Application startup: The database engine is being managed.")
    # The engine and other services are already created via module imports.
    # You can add startup checks here if needed (e.g., check db connection).
    await asyncio.to_thread(run_startup_tasks)
    yield
    
    # --- On Shutdown ---
    print("Application shutdown: Disposing of database engine connections.")
    engine.dispose() # Cleanly close all connections in the pool.

# Initialize the FastAPI app with the lifespan manager
app = FastAPI(lifespan=lifespan)

# Include the API router
app.include_router(router, prefix="/api")