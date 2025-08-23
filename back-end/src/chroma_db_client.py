import chromadb

def get_chroma_client():
    """Initializes and returns the ChromaDB client."""
    # Replace with your actual ChromaDB connection logic
    client = chromadb.PersistentClient(path="/path/to/your/chroma_db")
    print("ChromaDB client initialized.")
    return client

# Create the client once when this module is imported
chroma_client = get_chroma_client()