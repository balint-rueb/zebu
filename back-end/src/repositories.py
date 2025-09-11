from metrics_db.metrics_collector import MetricsCollector
from chroma_db_client import _create_chroma_client

#only import metrics_collector instance from here to ensure only a sigle instance is used across the app
metrics_collector = MetricsCollector()

chroma_client = _create_chroma_client()