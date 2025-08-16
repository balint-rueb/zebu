from fastapi import APIRouter, Depends
from dependencies import inject_chroma_client,inject_json_schema,inject_metrics_collector

from metrics_db.metrics_collector import MetricsCollector


router = APIRouter()


@router.get("/hardware-info",tags=["test"])
def test(
    metrics_collector:MetricsCollector = Depends(inject_metrics_collector)
    ):
    return [{"test":"test"}]