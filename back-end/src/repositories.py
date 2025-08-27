from metrics_db.metrics_collector import MetricsCollector

#only import metrics_collector instance from here to ensure only a sigle instance is used across the app
metrics_collector = MetricsCollector()