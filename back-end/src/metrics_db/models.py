from sqlalchemy import create_engine, Table, Column, Integer, String, Text, JSON, ForeignKey, Float, Identity, UniqueConstraint, FetchedValue, DateTime
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import OperationalError
from sqlalchemy import Index
from datetime import datetime, timezone

import os

"""
This code defines the database schema for a metrics database using SQLAlchemy ORM.
It includes tables for target tables, target columns, hardware specifications, large language models (LLMs),
embedding models, similarity metrics, natural language queries (NLQs), description generation prompts,
SQL generation prompts, and various configurations and metrics related to description and SQL generation processes.
Each table is represented as a class, with relationships defined between them to model the interactions and dependencies
between different entities in the database.
'relationship' attributes found in classes reflect foreign key relationships between tables and allow for a pythonic object-oriented way to navigate the database.
"""

# Base class for SQLAlchemy models
Base = declarative_base()

# This is an Association table that links Methods to their valid Prompts (Many-to-Many). Not all prompts can be used for every method.
method_prompt_association = Table(
    'method_prompt_association',
    Base.metadata,
    Column('method_id', Integer, ForeignKey('description_generation_method.id'), primary_key=True),
    Column('prompt_id', Integer, ForeignKey('description_generation_prompt.id'), primary_key=True)
)

# Table: target_tables
class TargetTable(Base):
    """
    Stores table names of the target database being described. I have this as a separate table (instead of storing table names as columns) to be more flexible in case the target database schema changes.
    This in combination with TableDescription and ColumnDescription storing descrptions as rows makes tables deep instead of wide, which is more in line with how databases are typically structured.
    """
    __tablename__ = 'target_tables'
    # unique id
    id = Column(Integer, primary_key=True)
    # Table name
    name = Column(String(100), unique=True, nullable=False)

    # Relationship
    # defines attribute of TargetTable class that holds a list of TargetColumn objects that are related to this TargetTable instance
    # 'back_populates' shows a bidirectional relationship between TargetTable and TargetColumn
    # where TargetTable has a list of TargetColumns and TargetColumn has a reference to its TargetTable. 'back_populates' also synchronizes the two sides of the relationship
    # so that changes in one side are reflected in the other side.
    target_columns = relationship("TargetColumn", back_populates="table")
    table_descriptions = relationship("TableDescription", back_populates="target_table")

# Table: target_columns
class TargetColumn(Base):
    """
    stores column names of the target database being described.
    """
    __tablename__ = 'target_columns'
    # Unique identifier for target column
    id = Column(Integer, primary_key=True)
    # Reference to target table
    table_id = Column(Integer, ForeignKey('target_tables.id'), nullable=False)
    # column name as found in database to describe
    name = Column(String(100), nullable=False)

    # Relationship
    table = relationship("TargetTable", back_populates="target_columns")
    column_descriptions = relationship("ColumnDescription", back_populates="target_column")

    # Sets up index on table_id and name for faster lookups
    # ensures that TargetColumn cant have duplicate names in the same table
    __table_args__ = (
        Index('idx_target_columns_table_id_name', 'table_id', 'name', unique=True),
        {'schema': None, 'extend_existing': True},
    )

# Table: hardware
class Hardware(Base):
    """
    Stores hardware specifications for the system running the experiments.
    This includes CPU type, number of CPU cores, and virtual memory size.
    This information is used to understand the effects of hardware on description generation and SQL generation performance.
    """
    __tablename__ = 'hardware'
    # CPU Information

    # Unique identifier for hardware configuration
    id = Column(Integer, primary_key=True)
    # CPU type (e.g., Intel i7, AMD Ryzen)
    cpu_type = Column(String(100), nullable=False)
    # number of CPU cores (e.g., 4, 8)
    cpu_cores = Column(Integer, nullable=False)
    # CPU architecture (e.g., x86_64, arm64) 
    cpu_architecture = Column(String(100), nullable=False)
    
    # Memory Information
    # Actual physical RAM in MB (e.g., 8192)
    physical_ram_mb = Column(Integer, nullable=False)

    # GPU Information (Optional for CPU-only setups)
    # These can be NULL if no GPU is present or used.
    gpu_model = Column(String(100), nullable=True)
    gpu_vram_gb = Column(Integer, nullable=True)
    gpu_count = Column(Integer, nullable=True)
    cuda_version = Column(String(20), nullable=True)
    rocm_version = Column(String(20), nullable=True)
    gpu_driver_version = Column(String(50), nullable=True)


    # Relationships
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="hardware")

    __table_args__ = (
        Index('idx_hardware_unique_cpu_config',
              'cpu_type', 'cpu_cores', 'cpu_architecture', 'physical_ram_mb',
              'gpu_model', 'gpu_vram_gb', 'gpu_count', 'cuda_version', 'rocm_version', 'gpu_driver_version',
              unique=True),
        {'schema': None, 'extend_existing': True},
    )

# Table: llm
class LLM(Base):
    """
    Stores names of LLMs used in the experiments.
    LLMs are used for generating descriptions and SQL queries based on natural language inputs.
    """
    __tablename__ = 'llm'
    # Unique identifier for LLM
    id = Column(Integer, primary_key=True)
    # model name (e.g., llama3.2, gpt-4)
    model_name = Column(String(100), unique=True, nullable=False)

    # Relationships
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="llm")
    sql_gen_configs = relationship("SQLGenConfig", back_populates="llm")

# Table: embedding_model
class EmbeddingModel(Base):
    """
    Stores names of embedding models used in the experiments.
    Embedding models are used to convert text into vector representations for similarity scoring.
    """
    __tablename__ = 'embedding_model'
    # Unique identifier for embedding model
    id = Column(Integer, primary_key=True)
    # model name (e.g., bert, sentence-transformer)
    model_name = Column(String(100), unique=True, nullable=False)

# Table: description_generation_method
class DescriptionGenerationMethod(Base):
    """
    Stores different methods used for description generation in the experiments.
    This allows tracking and comparing various strategies for generating descriptions.
    """
    __tablename__ = 'description_generation_method'
    # Unique identifier for description generation method
    id = Column(Integer, primary_key=True)
    # method name (e.g., simple, cot)
    method_name = Column(String(100), unique=True, nullable=False)
    # description of the method
    description = Column(Text, nullable=True)

    # Relationships
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="description_generation_method")

    # This is the list of allowed prompts for this method.
    prompts = relationship(
        "DescriptionGenerationPrompt",
        secondary=method_prompt_association,
        back_populates="description_generation_methods"
    )

# Table: sim_metric
class SimMetric(Base):
    """
    Stores similarity metrics used in the experiments.
    Different metrics can be used to measure the similarity between natural language queries and tables and columns.
    """
    __tablename__ = 'sim_metric'
    # Unique identifier 
    id = Column(Integer, primary_key=True)
    # metric name (e.g., cosine, euclidean)
    name = Column(String(100), unique=True, nullable=False)

    # Relationships
    table_sim_scores = relationship("TableSimScore", back_populates="sim_metric")
    column_sim_scores = relationship("ColumnSimScore", back_populates="sim_metric")

# Table: nlq
class NLQ(Base):
    """
    Holds natural language queries 
    """
    __tablename__ = 'nlq'
    # Unique identifier 
    id = Column(Integer, primary_key=True)
    # natural language query (e.g., "List all users")
    query = Column(String(500), nullable=False)
    # corresponding SQL query (e.g., "SELECT * FROM users") #let this be nullable for now for better flexibility
    gold_standard_sql = Column(String(1000), nullable=True)

    # Relationships
    column_sim_scores = relationship("ColumnSimScore", back_populates="nlq")
    table_sim_scores = relationship("TableSimScore", back_populates="nlq")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="nlq")

# Table: description_generation_prompt
class DescriptionGenerationPrompt(Base):
    """
    stores prompts for description generation.
    """
    __tablename__ = 'description_generation_prompt'
    
    id = Column(Integer, primary_key=True)
    # the prompt text
    prompt = Column(Text, nullable=False)

    # Relationship
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="prompt")

    # This is the list of methods that can use this prompt.
    description_generation_methods = relationship(
        "DescriptionGenerationMethod",
        secondary=method_prompt_association,
        back_populates="prompts"
    )

# Table: sql_gen_prompt
class SQLGenPrompt(Base):
    """
    stores prompts for SQL generation.
    """
    __tablename__ = 'sql_gen_prompt'
    
    id = Column(Integer, primary_key=True)
    # prompt text (e.g., "Convert this query to SQL...")
    prompt = Column(Text, nullable=False)

    # Relationship
    sql_gen_configs = relationship("SQLGenConfig", back_populates="prompt")

class ModelParameters(Base):
    __tablename__ = 'model_parameters'

    id = Column(Integer, primary_key=True)
    
    # Core generation parameters
    #default values if applicable turn off the model param = no effect
    temperature = Column(Float, nullable=False)
    top_p = Column(Float, nullable=False)
    min_p = Column(Float, nullable=False, default=0.0)
    top_k = Column(Integer, nullable=False)

    #alternative to temparature, sets surpise of output.
    #0=off, 1=v1, 2=v2
    mirostat = Column(Integer, nullable=False,default=0)
    #sets the level of surpirse in the output. Higher = more surprise.
    #default value is the same as Ollama default
    mirostat_tau = Column(Integer, nullable=False, default=5.0)
    #learning rate or how uickly the mirostat alg adjusts to level of surpirse in output. 
    #Lower learning rate means slower adjustment
    mirostat_eta = Column(Float,nullable=False,default=0.1)

    #size of context window to generate next token
    num_ctx = Column(Integer,nullable=False,default=2048)

    #how strongly to penalize repetitions. Lower values punish less
    #value of 1.0 means no penalty at all
    repeat_penalty = Column(Float,nullable=False,default=1.1)

    #Sets how far back for the model to look back to prevent repetition. 
    #(Default: 64, 0 = disabled, -1 = num_ctx)
    repeat_last_n = Column(Integer, nullable=False,default=64)
    
    # Use JSONB for stop sequences, as it flexibly handles null, one, or many.
    stop = Column(JSONB) 
    
    #for deterministic sampling behavior
    seed = Column(Integer,nullable=True)

    #Tail free sampling is used to reduce the impact of less probable tokens from the output. 
    #A higher value (e.g., 2.0) will reduce the impact more, while a value of 1.0 disables this setting. (default: 1)
    tfs_z = Column(Float,nullable=False,default=1.0)

    #Maximum number of tokens to predict when generating text.
    num_predict = Column(Integer,nullable=False,default=128)

    # Relationships to the config tables that use these parameters
    sql_gen_config = relationship("SQLGenConfig", back_populates="model_parameters")
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="model_parameters")

    # This constraint is the key: it prevents duplicate parameter sets.
    __table_args__ = (
        UniqueConstraint('temperature', 'top_p', 'top_k', 'min_p', 'repeat_penalty','repeat_last_n', 'mirostat','mirostat_tau','mirostat_eta','num_ctx', 'stop', 'seed','tfs_z','num_predict', name='uq_model_parameters'),
    )
    def to_dict(self):
        """Converts the model's columns into a dictionary."""
        return {c.name: getattr(self, c.name) for c in self.__table__.columns if c.name != 'id'}

# Table: description_generation_config
class DescriptionGenerationConfig(Base):
    """
    stores configurations for description generation including the prompt used, hw used, llm used, as well as llm model params like temperature.
    """
    __tablename__ = 'description_generation_config'
   
    id = Column(Integer, primary_key=True)
    # Reference to hardware configuration
    hw_id = Column(Integer, ForeignKey('hardware.id'), nullable=False)
    # Reference to description generation prompt
    prompt_id = Column(Integer, ForeignKey('description_generation_prompt.id'), nullable=False)
    # Reference to LLM used for description generation
    llm_id = Column(Integer, ForeignKey('llm.id'), nullable=False)
    # model parameters (e.g., temperature, max_tokens)
    model_params_id = Column(Integer, ForeignKey('model_parameters.id'),nullable=False)
    # Reference to description generation method
    description_generation_method_id = Column(Integer, ForeignKey('description_generation_method.id'), nullable=True)

    # Relationships
    hardware = relationship("Hardware", back_populates="description_generation_config")
    prompt = relationship("DescriptionGenerationPrompt", back_populates="description_generation_config")
    llm = relationship("LLM", back_populates="description_generation_config")
    description_generation_method = relationship("DescriptionGenerationMethod", back_populates="description_generation_config")
    description_runs = relationship("DescriptionRun", back_populates="description_generation_config")
    model_parameters = relationship("ModelParameters", back_populates="description_generation_config")


class ActiveDescriptionRun(Base):
    """
    Stores a reference to the description_run that is currently
    "active" and being used for generating embeddings and SQL.
    
    This table should ideally contain only one row.
    """
    __tablename__ = 'active_description_run'
    
    id = Column(Integer, primary_key=True)
    
    # The ID of the currently active description run
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, unique=True)
    
    # Timestamp for when this run was set as active
    activated_at = Column(DateTime, default= lambda: datetime.now(timezone.utc))

    # Relationship to the DescriptionRun
    description_run = relationship(
        "DescriptionRun", 
        back_populates="active_description_run" 
    )

# Table: description_run
class DescriptionRun(Base):
    """
    Since LLMs are non-deterministic, I want to run each set of configs repeatedly and average out the results. 
    This table stores the high-level summary metrics for a single generation run.
    """
    __tablename__ = 'description_run'

    # --- Core ID and Run Info ---

    id = Column(Integer, primary_key=True)
   
    # The 'run' column is now an ordinary integer column
    # Its value will be set by a database trigger to allow for per-group incrementation
    run = Column(Integer, server_default=FetchedValue(), nullable=False)
    
    # Reference to description generation configuration used in this run
    description_generation_config_id = Column(Integer, ForeignKey('description_generation_config.id'), nullable=False)

    # --- METRIC BUCKET 1: Hallucinations (LLM made things up) ---
    
    # count of hallucinated tables generated by the LLM
    # (Primarily for future generators that might create new tables)
    hallucinated_tables = Column(Integer, nullable=False, default=0)
    
    # count of hallucinated columns generated by the LLM
    # (LLM returned a column_name that wasn't in the input schema for that table)
    hallucinated_columns = Column(Integer, nullable=False, default=0)

    # Counts when an FK does *not* exist, but the LLM hallucinated a description anyway.
    hallucinated_fk_description= Column(Integer, nullable=False, default=0)

    # --- METRIC BUCKET 2: Omissions (LLM forgot items in a VALID response) ---
    
    # count of forgotten tables (present in schema but not described by LLM)
    # (Tracks when a valid JSON response was returned, but the 'table_description' key was missing or empty)
    forgotten_tables = Column(Integer, nullable=False, default=0)
    
    # count of forgotten columns (present in schema but not described by LLM)
    # (Tracks when a valid JSON response was returned, but one or more expected columns were missing from the 'columns' list)
    forgotten_columns = Column(Integer, nullable=False, default=0)

    # Counts when an FK exists, but the LLM failed to provide a description for it.
    forgotten_fk_description = Column(Integer, nullable=False, default=0)

    # --- METRIC BUCKET 3: Failures (Data lost due to errors) ---
    
    # --- Sub-bucket 3a: Request Failures (e.g., Timeout, 500 error) ---
    # The number of generation *units* (tables or columns) that failed due to a network/server error.
    request_failure_tables = Column(Integer, nullable=False, default=0)
    # The *total number of columns* lost because of these table-level request failures.
    request_failure_columns = Column(Integer, nullable=False, default=0)

    # --- Sub-bucket 3b: Non-JSON Responses (LLM output was un-parseable) ---
    # The number of generation *units* (tables or columns) that returned raw text instead of valid JSON.
    non_json_response_tables = Column(Integer, nullable=False, default=0)
    # The *total number of columns* lost because of these non-JSON responses.
    non_json_response_columns = Column(Integer, nullable=False, default=0)
    
    # --- Sub-bucket 3c: Malformed Responses (JSON was valid, but structure was wrong) ---
    # The number of generation *units* (tables or columns) that returned JSON with an invalid internal structure (e.g., missing 'columns' key).
    malformed_response_tables = Column(Integer, nullable=False, default=0)
    # The *total number of columns* lost because of these malformed JSON responses.
    malformed_response_columns = Column(Integer, nullable=False, default=0)

    # --- Relationships ---
    description_generation_config = relationship("DescriptionGenerationConfig", back_populates="description_runs")
    table_descriptions = relationship("TableDescription", back_populates="description_run")
    column_descriptions = relationship("ColumnDescription", back_populates="description_run")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="description_run")
    table_sim_scores = relationship("TableSimScore", back_populates="description_run")
    column_sim_scores = relationship("ColumnSimScore", back_populates="description_run")
    active_description_run= relationship("ActiveDescriptionRun",back_populates="description_run",uselist=False)
    
    # This links to the detailed error log, which stores the *why* for each failure counted above.
    events = relationship("RunEventLog", back_populates="run", cascade="all, delete-orphan")

    # index and unique constraint
    __table_args__ = (
        Index('idx_description_run_config', 'run', 'description_generation_config_id', unique=True),
        {'schema': None, 'extend_existing': True},
    )
# Table: run_event_logs
class RunEventLog(Base):
    """
    Stores detailed, individual event messages that occur during a description run.
    This provides a detailed log for debugging failures and data to analyize, complementing the
    summary counts in the 'description_run' table.
    """
    __tablename__ = 'run_event_logs'
    
    id = Column(Integer, primary_key=True)
    
    # Foreign key to link back to the specific run
    run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, index=True)
    
    # The name of the table being processed when the error occurred
    table_name = Column(String(255), nullable=False)

    # NULL for table-level errors
    column_name = Column(String(255), nullable=True)
    
    # The type of error (e.g., 'JSONDecodeError', 'RequestException', 'Timeout')
    event_type = Column(String(100), nullable=False)
    
    # The full error message or stack trace for debugging
    details = Column(Text, nullable=True)

    # Relationship back to DescriptionRun
    run = relationship("DescriptionRun", back_populates="events")
    
    __table_args__ = (
        # 1. Composite index for drilling down into a specific run's events
        Index('ix_run_event_logs_run_id_event_type', 'run_id', 'event_type'),
        
        # 2. Standalone index for global analytics by event type
        Index('ix_run_event_logs_event_type', 'event_type'),
        
        # 3. Standalone index for global analytics by table name
        Index('ix_run_event_logs_table_name', 'table_name'),
        
        {'schema': None, 'extend_existing': True},
    )


# Table: table_description
class TableDescription(Base):
    """
    Stores LLM-generated descriptions for tables of a target database.
    """
    __tablename__ = 'table_description'
    
    id = Column(Integer, primary_key=True)
    # Reference to description run
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, index=True)
    # Reference to the target table being described
    target_table_id = Column(Integer, ForeignKey('target_tables.id'), nullable=False, index=True)
    # The description generated by the LLM
    table_description = Column(Text, nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="table_descriptions")
    target_table = relationship("TargetTable", back_populates="table_descriptions")
    table_sim_scores = relationship("TableSimScore", back_populates="table_description")

    # Composite index for performance
    __table_args__ = (
        Index('idx_table_description_run_table', 'description_run_id', 'target_table_id'),
        {'schema': None, 'extend_existing': True},
    )

# Table: column_description
class ColumnDescription(Base):
    """
    stores LLM-generated descriptions for columns of a target database.
    """
    __tablename__ = 'column_description'

    id = Column(Integer, primary_key=True)
    # Reference to description run
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, index=True)
    # Reference to target column
    target_column_id = Column(Integer, ForeignKey('target_columns.id'), nullable=False, index=True)
    
# LLM-generated description for the column
    column_description = Column(Text, nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="column_descriptions")
    target_column = relationship("TargetColumn", back_populates="column_descriptions")
    column_sim_scores = relationship("ColumnSimScore", back_populates="column_description")

    # Composite index for performance
    __table_args__ = (
        Index('idx_column_description_run_column', 'description_run_id', 'target_column_id'),
        {'schema': None, 'extend_existing': True}
    )

# Table: table_sim_score
class TableSimScore(Base):
    """
    Stores the actual similarity score of a table given its description and a natural language query.
    """
    __tablename__ = 'table_sim_score'
   
    id = Column(Integer, primary_key=True)
    #refrences the description run id
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False)
    # Reference to table description
    table_description_id = Column(Integer, ForeignKey('table_description.id'), nullable=True)
    #embedded text
    embedding_text = Column(Text, nullable=False)
    # similarity score
    score = Column(Float, nullable=False)

    sim_metric_id = Column(Integer, ForeignKey('sim_metric.id'), nullable=False)
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="table_sim_scores")
    table_description = relationship("TableDescription", back_populates="table_sim_scores")
    nlq = relationship("NLQ", back_populates="table_sim_scores")
    sim_metric = relationship("SimMetric", back_populates="table_sim_scores")

# Table: column_sim_score
class ColumnSimScore(Base):
    """
    Stores the actual similarity score of a column given its description and a natural language query.
    """
    __tablename__ = 'column_sim_score'
    
    id = Column(Integer, primary_key=True)
    #refrences the description run id
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False)
    # Reference to column description
    column_description_id = Column(Integer, ForeignKey('column_description.id'), nullable=True)
    #embedded text
    embedding_text = Column(Text, nullable=False)
    # similarity score
    score = Column(Float, nullable=False)
    # sim metric used
    sim_metric_id = Column(Integer, ForeignKey('sim_metric.id'), nullable=False)
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="table_sim_scores")
    column_description = relationship("ColumnDescription", back_populates="column_sim_scores")
    nlq = relationship("NLQ", back_populates="column_sim_scores")
    sim_metric = relationship("SimMetric", back_populates="column_sim_scores")


# Table: selection_process
class SelectionProcess(Base):
    """
    stores descriptions of how most similar tables and columns were selected for SQL generation.
    """
    __tablename__ = 'selection_process'
    
    id = Column(Integer, primary_key=True)
    # text description of the selection process
    description = Column(Text, nullable=False)

    # Relationship
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="selection_process")

# Table: sql_gen_config
class SQLGenConfig(Base):
    """
    stores configurations for SQL generation.
    """
    __tablename__ = 'sql_gen_config'
    
    id = Column(Integer, primary_key=True)
    # Reference to SQL generation prompt
    prompt_id = Column(Integer, ForeignKey('sql_gen_prompt.id'), nullable=False)
    # Reference to large language model used for SQL generation
    llm_id = Column(Integer, ForeignKey('llm.id'), nullable=False)
    # Describe model parameters (e.g., temperature, max_tokens)
    model_params_id = Column(Integer, ForeignKey('model_parameters.id'),nullable=False)

    # Relationships
    prompt = relationship("SQLGenPrompt", back_populates="sql_gen_configs")
    llm = relationship("LLM", back_populates="sql_gen_configs")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="sql_gen_config")
    model_parameters = relationship("ModelParameters",back_populates="sql_gen_config")

# Table: sql_gen_metrics
class SQLGenMetrics(Base):
    """
    stores metrics for SQL generation experiments.
    """
    __tablename__ = 'sql_gen_metrics'
    
    id = Column(Integer, primary_key=True)
    
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)
    
    sql_gen_config_id = Column(Integer, ForeignKey('sql_gen_config.id'), nullable=False)
    
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False)
    
    selection_process_id = Column(Integer, ForeignKey('selection_process.id'), nullable=False)

    generated_sql = Column(Text, nullable=False)
    # contains the metrics (e.g., execution accuracy, other metrics)
    sql_gen_metrics = Column(JSONB, nullable=False)

    # Relationships
    nlq = relationship("NLQ", back_populates="sql_gen_metrics")
    sql_gen_config = relationship("SQLGenConfig", back_populates="sql_gen_metrics")
    description_run = relationship("DescriptionRun", back_populates="sql_gen_metrics")
    selection_process = relationship("SelectionProcess", back_populates="sql_gen_metrics")

    # Composite index for performance
    __table_args__ = (
        Index('idx_sql_gen_metrics_keys', 'nlq_id', 'sql_gen_config_id', 'description_run_id', 'selection_process_id'),
        {'schema': None, 'extend_existing': True},
    )

def get_db_enigne():
    """Creates and returns a SQLAlchemy engine."""
    try:
        db_url = f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}@db:5432/{os.environ['POSTGRES_DB']}"
        engine = create_engine(db_url)
        # The function no longer manages the schema, it just connects.
        return engine
    except Exception as e:
        print(f"Database connection failed: {e}")
        raise