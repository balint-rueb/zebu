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

#The DB query fetches some tables that are not relevant or cant be accessed.
#This list is used to filter those tables out from the final schema.
TABLES_TO_EXCLUDE = [
    'ar_internal_metadata',
    'data_sources_data_points',
    ' personal_data_admins',
    'personal_data_beneficiaries',
    'personal_data_claims',
    'personal_data_generic_agents',
    'survey_responses'
]

FK_MAPPINGS_PATH = 'utils/elucid_foreign_keys.json'  # Path to foreign key mappings file