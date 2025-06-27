import set_up as hf
import os
import psycopg2



DB = os.getenv("DB")
PATH_TO_DB = os.getenv("PATH_TO_DB")

def get_db_connection(db_url):
    try:
        return psycopg2.connect(db_url)
    except Exception as e:
        raise



conn = get_db_connection(DB)

#1. Get DB info
db_info = hf.extract_db_information(conn)
schema = hf.build_db_schema(conn,db_info)
json_schema = hf.format_schema_to_json(schema)