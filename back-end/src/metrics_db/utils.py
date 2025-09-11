from sqlalchemy import create_engine, text
from metrics_db.models import Base # Import your declarative Base
import os
import platform
import psutil
import cpuinfo
import GPUtil

USE_GPU = os.getenv("USE_GPU")

def get_metrics_db_enigne():
    """Creates and returns a SQLAlchemy engine."""
    try:
        db_url = f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}@db:5432/{os.environ['POSTGRES_DB']}"
        engine = create_engine(db_url)
        # The function no longer manages the schema, it just connects.
        return engine
    except Exception as e:
        print(f"Database connection failed: {e}")
        raise


def get_current_hardware_info():
    """Gathers comprehensive hardware information from the current system."""
    hardware_data = {}

    # CPU Information
    cpu_info = cpuinfo.get_cpu_info()
    hardware_data['cpu_type'] = cpu_info.get('brand_raw', 'Unknown CPU')
    hardware_data['cpu_cores'] = psutil.cpu_count(logical=False) # Physical cores
    hardware_data['cpu_architecture'] = platform.machine() # e.g., 'x86_64', 'arm64'

    # Memory Information
    virtual_memory = psutil.virtual_memory()
    hardware_data['physical_ram_mb'] = round(virtual_memory.total / (1024 * 1024)) # Convert bytes to MB

    # GPU Information
    if USE_GPU:
        gpus = GPUtil.getGPUs()
        if gpus:
            # Assuming you want to capture details of the first GPU or aggregate
            #gpu = gpus[0]
            #hardware_data['gpu_model'] = gpu.name
            #hardware_data['gpu_vram_gb'] = round(gpu.memoryTotal / 1024) # Convert MB to GB
            #hardware_data['gpu_count'] = len(gpus)
            ## Getting CUDA/ROCm version and driver version can be more involved.
            # Often requires parsing output of `nvidia-smi` or `rocminfo`.
            # For simplicity, Ill leave this blank for now.
            pass
        else:
            hardware_data['gpu_model'] = None
            hardware_data['gpu_vram_gb'] = 0
            hardware_data['gpu_count'] = 0
            hardware_data['cuda_version'] = None
            hardware_data['rocm_version'] = None
            hardware_data['gpu_driver_version'] = None
    else:
        hardware_data['gpu_model'] = None
        hardware_data['gpu_vram_gb'] = 0
        hardware_data['gpu_count'] = 0
        hardware_data['cuda_version'] = None
        hardware_data['rocm_version'] = None
        hardware_data['gpu_driver_version'] = None

    return hardware_data


def drop_all_tables():
    # --- WARNING: This will permanently delete all data. ---

    # Your database connection URL
    db_url = f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}@db:5432/{os.environ['POSTGRES_DB']}"
    engine = create_engine(db_url)

    print("Connecting to the database to drop all tables...")

    # Drop all tables registered with SQLAlchemy's Base
    Base.metadata.drop_all(engine)
    print("SQLAlchemy-managed tables dropped.")

    # Drop the alembic_version table with a raw SQL command
    with engine.connect() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version;"))
        conn.commit() # DDL in a transaction block needs a commit

    print("Alembic version table dropped. The database is now empty.")