# holds wrapper functions for the objects in the context dict from main
from context import context

def inject_metrics_collector():
    return context.get("metrics_collector")

def inject_chroma_client():
    return context.get("chroma_client")

def inject_json_schema():
    return context.get("json_schema")

