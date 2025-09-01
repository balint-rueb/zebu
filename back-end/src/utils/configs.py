#this class holds configs in dicts that are used by varios parts of the codebase such as chroma db, ollama, etc.

chroma_db_config = {
    "hnsw" : {
        "space" : "cosine"
    }
}

#stores llm specific configurations
llm_config = {}

#stores ollama specific configurations
ollama_config={}

LOG_LEVEL = "INFO"  # Options: DEBUG, INFO, WARNING, ERROR, CRITICAL
