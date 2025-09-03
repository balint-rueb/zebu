import chromadb
import logging
import os
from utils.env import VECTOR_DB

# --- Configuration ---
# Use an environment variable or a config file for flexibility.
# Default to a local path if the variable isn't set.


logger = logging.getLogger(__name__)

# --- Client Instantiation ---

def _create_chroma_client():
    """
    Private function to initialize the ChromaDB client.
    This will only be called once when the module is first imported.
    """
    try:
        logger.info(f"Connecting to ChromaDB")
        # Create the PersistentClient instance.
        client = chromadb.PersistentClient()
        logger.info("ChromaDB client connected successfully.")
        return client
    except Exception as e:
        logger.error(f"Fatal: ChromaDB connection failed: {e}")
        # Raising the exception here will stop the application from starting
        # if the database connection is essential.
        raise

# This is the key: The function is called ONCE when the module is imported.
# The resulting client object is stored in the 'chroma_client' variable.
chroma_client = _create_chroma_client()
