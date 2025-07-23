from sqlalchemy import create_engine, Column, Integer, String, Text, JSON, ForeignKey, Float, Identity
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import OperationalError
from sqlalchemy import Index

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
    descr_gen_configs = relationship("DescrGenConfig", back_populates="hardware")
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="hardware")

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
    descr_gen_configs = relationship("DescrGenConfig", back_populates="llm")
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

    # Relationship
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="embedding_model")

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
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="sim_metric")
    sim_scores = relationship("SimScores", back_populates="sim_metric")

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
    # corresponding SQL query (e.g., "SELECT * FROM users")
    gold_standard_sql = Column(String(1000), nullable=False)

    # Relationships
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="nlq")
    sim_scores = relationship("SimScores", back_populates="nlq")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="nlq")

# Table: descr_gen_prompt
class DescrGenPrompt(Base):
    """
    stores prompts for description generation.
    """
    __tablename__ = 'descr_gen_prompt'
    
    id = Column(Integer, primary_key=True)
    # the prompt text
    prompt = Column(Text, nullable=False)

    # Relationship
    descr_gen_configs = relationship("DescrGenConfig", back_populates="prompt")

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

# Table: descr_gen_config
class DescrGenConfig(Base):
    """
    stores configurations for description generation including the prompt used, hw used, llm used, as well as ollama configs and llm model params like temperature.
    """
    __tablename__ = 'descr_gen_config'
   
    id = Column(Integer, primary_key=True)
    # Reference to hardware configuration
    hw_id = Column(Integer, ForeignKey('hardware.id'), nullable=False)
    # Reference to description generation prompt
    prompt_id = Column(Integer, ForeignKey('descr_gen_prompt.id'), nullable=False)
    # Reference to LLM used for description generation
    llm_id = Column(Integer, ForeignKey('llm.id'), nullable=False)
    # model parameters (e.g., temperature, max_tokens)
    model_params = Column(JSONB, nullable=False)
    # Describe Ollama-specific configuration (e.g., API settings)
    ollama_config = Column(JSONB, nullable=False)

    # Relationships
    hardware = relationship("Hardware", back_populates="descr_gen_configs")
    prompt = relationship("DescrGenPrompt", back_populates="descr_gen_configs")
    llm = relationship("LLM", back_populates="descr_gen_configs")
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="description_gen_config")
    description_runs = relationship("DescriptionRun", back_populates="descr_gen_config")

# Table: description_run
class DescriptionRun(Base):
    """
    Since LLMs are non-deterministic, I want to run each set of configs repeatedly and average out the results. 
    """
    __tablename__ = 'description_run'

    id = Column(Integer, primary_key=True)
   
    run = Column(Integer, Identity(), nullable=False)
    # Reference to description generation configuration used in this run
    descr_gen_config_id = Column(Integer, ForeignKey('descr_gen_config.id'), nullable=False)
    # count of hallucinated tables generated by the LLM
    hallucinated_tables = Column(Integer, nullable=False)
    # count of hallucinated columns generated by the LLM
    hallucinated_columns = Column(Integer, nullable=False)

    # Relationships
    descr_gen_config = relationship("DescrGenConfig", back_populates="description_runs")
    table_descriptions = relationship("TableDescription", back_populates="description_run")
    column_descriptions = relationship("ColumnDescription", back_populates="description_run")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="sql_gen_metrics")

    # index and unique constraint ensures that each run with a specific configuration is unique
    # this allows to run the same configuration multiple times and store the results separately
    # the index on 'run' and 'descr_gen_config_id' allows for fast lookups of runs by their configuration and run number
    # this is useful for averaging results across multiple runs with the same configuration
    __table_args__ = (
        Index('idx_description_run_run_config', 'run', 'descr_gen_config_id', unique=True),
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
    # Reference to table description
    table_description_id = Column(Integer, ForeignKey('table_description.id'), nullable=False)
    # similarity score
    score = Column(Float, nullable=False)

    # Relationships
    table_description = relationship("TableDescription", back_populates="table_sim_scores")
    sim_scores = relationship("SimScores", back_populates="table_sim_score")

# Table: column_sim_score
class ColumnSimScore(Base):
    """
    Stores the actual similarity score of a column given its description and a natural language query.
    """
    __tablename__ = 'column_sim_score'
    
    id = Column(Integer, primary_key=True)
    # Reference to column description
    column_description_id = Column(Integer, ForeignKey('column_description.id'), nullable=False)
    # similarity score
    score = Column(Float, nullable=False)

    # Relationships
    column_description = relationship("ColumnDescription", back_populates="column_sim_scores")
    sim_scores = relationship("SimScores", back_populates="column_sim_score")

# Table: sim_scores
class SimScores(Base):
    """
    Table that holds nlq_score, sim_metric_score used and references table and column similarity scores
    """
    __tablename__ = 'sim_scores'
    
    id = Column(Integer, primary_key=True)
    # sim metric used
    sim_metric_id = Column(Integer, ForeignKey('sim_metric.id'), nullable=False)
    # table similarity score
    table_sim_score_id = Column(Integer, ForeignKey('table_sim_score.id'), nullable=False)
    # column similarity score
    column_sim_score_id = Column(Integer, ForeignKey('column_sim_score.id'), nullable=False)
    
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)

    # Relationships
    sim_metric = relationship("SimMetric", back_populates="sim_scores")
    table_sim_score = relationship("TableSimScore", back_populates="sim_scores")
    column_sim_score = relationship("ColumnSimScore", back_populates="sim_scores")
    nlq = relationship("NLQ", back_populates="sim_scores")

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
    model_params = Column(JSONB, nullable=False)

    # Relationships
    prompt = relationship("SQLGenPrompt", back_populates="sql_gen_configs")
    llm = relationship("LLM", back_populates="sql_gen_configs")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="sql_gen_config")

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
    # contains the metrics (e.g., execution accuracy, other metrics)
    metrics = Column(JSONB, nullable=False)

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

#currently have drop_tables as a parameter to allow for easy testing and re-initialization of the database
def initialize_metrics_database(drop_tables=False):
    try:
        db_url = f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}@db:5432/{os.environ['POSTGRES_DB']}"
        engine = create_engine(db_url)
        if drop_tables:
            print("Dropping all existing tables...")
            Base.metadata.drop_all(engine)
            print("Tables dropped.")
        Base.metadata.create_all(engine, checkfirst=True)
        print("Tables created successfully.")
        return engine
    except OperationalError as e:
        print(f"Database connection failed: {e}")
        raise
    except Exception as e:
        print(f"An unexpected error occurred during database initialization: {e}")
        raise

if __name__ == "__main__":
    initialize_metrics_database()