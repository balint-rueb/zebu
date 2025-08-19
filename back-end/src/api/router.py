from fastapi import APIRouter, Depends
from api.dependencies import inject_chroma_client,inject_json_schema,inject_metrics_collector

from metrics_db.metrics_collector import MetricsCollector


router = APIRouter()


@router.get("/available-models",tags=["test"])
def get_available_models():
    return [{"test":"test"}]


@router.get("/test",tags=["test"])
def test_api():
    return "API is alive"