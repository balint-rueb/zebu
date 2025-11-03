from metrics_db.metrics_collector import MetricsCollector
from chroma_db_client import _create_chroma_client
from target_db_connection_pool import TargetDBConnectionPool
from api.description_generation.description_generator_factory import DescriptionGeneratorFactory

#module is used to create single instances of objects on first import and then reuse them across the app
#

metrics_collector = MetricsCollector()

chroma_client = _create_chroma_client()

target_connection_pool = TargetDBConnectionPool()

description_generator_factory = DescriptionGeneratorFactory()   