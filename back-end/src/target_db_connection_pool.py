from utils.env import TARGET_DB
import logging
import psycopg2.pool
from contextlib import contextmanager

logger = logging.getLogger(__name__)

class TargetDBConnectionPool:
    def __init__(self):
        self.connection_pool = None
        try:
            logger.info("Creating new psycopg2 connection pool...")
            connection_pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=10,  # Adjust max connections based on your app's needs
                dsn=TARGET_DB
            )
            self.connection_pool = connection_pool
        except Exception as e:
            logger.error(f"Database connection pool creation failed: {e}")
            raise

    @contextmanager
    def get_db_connection(self):
        """
        A context manager to get a connection from the pool and automatically return it.
        Should be used in the following way:
        with target_db_connection_pool.get_db_connection() as conn:
            # use conn here
        """
        if self.connection_pool is None:
            raise ConnectionError("Database connection pool is not initialized.")
        
        conn = None
        try:
            # Get a connection from the pool
            conn = self.connection_pool.getconn()
            # Yield the connection to be used within the 'with' block
            yield conn
        except Exception as e:
            logger.error(f"Error during database operation: {e}")
            # Reraise the exception so the caller can handle it
            raise
        finally:
            # This block is always executed, ensuring the connection is returned
            if conn:
                self.connection_pool.putconn(conn)
                logger.debug("Database connection returned to the pool.")


