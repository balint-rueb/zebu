from sqlalchemy import create_engine, Column, Integer, String, Text, JSON, ForeignKey, Float
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import JSONB

# Base class for SQLAlchemy models
Base = declarative_base()

# Table: target_tables
class TargetTable(Base):
    """
    TODO: Describe the purpose of the target_tables table (e.g., stores table names of the target database being described).
    """
    __tablename__ = 'target_tables'
    # TODO: Unique identifier for target table
    id = Column(Integer, primary_key=True)
    # TODO: Describe the table name (e.g., users, orders)
    name = Column(String(100), unique=True, nullable=False)

    # Relationship
    target_columns = relationship("TargetColumn", back_populates="table")
    table_descriptions = relationship("TableDescription", back_populates="target_table")

# Table: target_columns
class TargetColumn(Base):
    """
    TODO: Describe the purpose of the target_columns table (e.g., stores column names of the target database being described).
    """
    __tablename__ = 'target_columns'
    # TODO: Unique identifier for target column
    id = Column(Integer, primary_key=True)
    # TODO: Reference to target table
    table_id = Column(Integer, ForeignKey('target_tables.id'), nullable=False)
    # TODO: Describe the column name (e.g., id, name)
    name = Column(String(100), nullable=False)

    # Relationship
    table = relationship("TargetTable", back_populates="target_columns")
    column_descriptions = relationship("ColumnDescription", back_populates="target_column")

    # Unique constraint on table_id and name
    __table_args__ = (
        {'schema': None, 'extend_existing': True, 'indexes': [{'name': 'idx_target_columns_table_id_name', 'columns': ['table_id', 'name'], 'unique': True}]},
    )

# Table: hardware
class Hardware(Base):
    """
    TODO: Describe the purpose of the hardware table (e.g., stores hardware specifications for running models).
    """
    __tablename__ = 'hardware'
    # TODO: Unique identifier for hardware configuration
    id = Column(Integer, primary_key=True)
    # TODO: Describe CPU type (e.g., Intel i7, AMD Ryzen)
    cpu_type = Column(String(50), nullable=False)
    # TODO: Describe number of CPU cores (e.g., 4, 8)
    cpu_cores = Column(Integer, nullable=False)
    # TODO: Describe virtual memory in MB (e.g., 8192)
    virt_mem = Column(Integer, nullable=False)

    # Relationships
    descr_gen_configs = relationship("DescrGenConfig", back_populates="hardware")
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="hardware")

# Table: llm
class LLM(Base):
    """
    TODO: Describe the purpose of the llm table (e.g., stores large language model metadata).
    """
    __tablename__ = 'llm'
    # TODO: Unique identifier for LLM
    id = Column(Integer, primary_key=True)
    # TODO: Describe model name (e.g., llama3.2, gpt-4)
    model_name = Column(String(100), unique=True, nullable=False)

    # Relationships
    descr_gen_configs = relationship("DescrGenConfig", back_populates="llm")
    sql_gen_configs = relationship("SQLGenConfig", back_populates="llm")

# Table: embedding_model
class EmbeddingModel(Base):
    """
    TODO: Describe the purpose of the embedding_model table (e.g., stores embedding model metadata).
    """
    __tablename__ = 'embedding_model'
    # TODO: Unique identifier for embedding model
    id = Column(Integer, primary_key=True)
    # TODO: Describe model name (e.g., bert, sentence-transformer)
    model_name = Column(String(100), unique=True, nullable=False)

    # Relationship
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="embedding_model")

# Table: sim_metric
class SimMetric(Base):
    """
    TODO: Describe the purpose of the sim_metric table (e.g., stores similarity metric types).
    """
    __tablename__ = 'sim_metric'
    # TODO: Unique identifier for similarity metric
    id = Column(Integer, primary_key=True)
    # TODO: Describe metric name (e.g., cosine, euclidean)
    name = Column(String(100), unique=True, nullable=False)

    # Relationships
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="sim_metric")
    sim_scores = relationship("SimScores", back_populates="sim_metric")

# Table: nlq
class NLQ(Base):
    """
    TODO: Describe the purpose of the nlq table (e.g., stores natural language queries and their SQL equivalents).
    """
    __tablename__ = 'nlq'
    # TODO: Unique identifier for natural language query
    id = Column(Integer, primary_key=True)
    # TODO: Describe the natural language query (e.g., "List all users")
    query = Column(String(500), nullable=False)
    # TODO: Describe the corresponding SQL query (e.g., "SELECT * FROM users")
    gold_standard_sql = Column(String(1000), nullable=False)

    # Relationships
    similarity_score_configs = relationship("SimilarityScoreConfig", back_populates="nlq")
    sim_scores = relationship("SimScores", back_populates="nlq")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="nlq")

# Table: descr_gen_prompt
class DescrGenPrompt(Base):
    """
    TODO: Describe the purpose of the descr_gen_prompt table (e.g., stores prompts for description generation).
    """
    __tablename__ = 'descr_gen_prompt'
    # TODO: Unique identifier for description generation prompt
    id = Column(Integer, primary_key=True)
    # TODO: Describe the prompt text (e.g., "Generate a description for...")
    prompt = Column(Text, nullable=False)

    # Relationship
    descr_gen_configs = relationship("DescrGenConfig", back_populates="prompt")

# Table: sql_gen_prompt
class SQLGenPrompt(Base):
    """
    TODO: Describe the purpose of the sql_gen_prompt table (e.g., stores prompts for SQL generation).
    """
    __tablename__ = 'sql_gen_prompt'
    # TODO: Unique identifier for SQL generation prompt
    id = Column(Integer, primary_key=True)
    # TODO: Describe the prompt text (e.g., "Convert this query to SQL...")
    prompt = Column(Text, nullable=False)

    # Relationship
    sql_gen_configs = relationship("SQLGenConfig", back_populates="prompt")

# Table: descr_gen_config
class DescrGenConfig(Base):
    """
    TODO: Describe the purpose of the descr_gen_config table (e.g., stores configurations for description generation).
    """
    __tablename__ = 'descr_gen_config'
    # TODO: Unique identifier for description generation configuration
    id = Column(Integer, primary_key=True)
    # TODO: Reference to hardware configuration
    hw_id = Column(Integer, ForeignKey('hardware.id'), nullable=False)
    # TODO: Reference to description generation prompt
    prompt_id = Column(Integer, ForeignKey('descr_gen_prompt.id'), nullable=False)
    # TODO: Reference to large language model
    llm_id = Column(Integer, ForeignKey('llm.id'), nullable=False)
    # TODO: Describe model parameters (e.g., temperature, max_tokens)
    model_params = Column(JSONB, nullable=False)
    # TODO: Describe Ollama-specific configuration (e.g., API settings)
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
    TODO: Describe the purpose of the description_run table (e.g., stores metadata for each description generation run, including hallucination counts).
    """
    __tablename__ = 'description_run'
    # TODO: Unique identifier for description run
    id = Column(Integer, primary_key=True)
    # TODO: Describe the run number or identifier
    run = Column(Integer, nullable=False)
    # TODO: Reference to description generation configuration
    descr_gen_config_id = Column(Integer, ForeignKey('descr_gen_config.id'), nullable=False)
    # TODO: Describe the count of hallucinated tables generated by the LLM
    hallucinated_tables = Column(Integer, nullable=False)
    # TODO: Describe the count of hallucinated columns generated by the LLM
    hallucinated_columns = Column(Integer, nullable=False)

    # Relationships
    descr_gen_config = relationship("DescrGenConfig", back_populates="description_runs")
    table_descriptions = relationship("TableDescription", back_populates="description_run")
    column_descriptions = relationship("ColumnDescription", back_populates="description_run")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="description_run")

    # Unique constraint on run and descr_gen_config_id
    __table_args__ = (
        {'schema': None, 'extend_existing': True, 'indexes': [{'name': 'idx_description_run_run_config', 'columns': ['run', 'descr_gen_config_id'], 'unique': True}]},
    )

# Table: table_description
class TableDescription(Base):
    """
    TODO: Describe the purpose of the table_description table (e.g., stores LLM-generated descriptions for tables of a target database).
    """
    __tablename__ = 'table_description'
    # TODO: Unique identifier for table description
    id = Column(Integer, primary_key=True)
    # TODO: Reference to description run (run number and config)
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, index=True)
    # TODO: Reference to the target table being described
    target_table_id = Column(Integer, ForeignKey('target_tables.id'), nullable=False, index=True)
    # TODO: Describe the LLM-generated description for the table
    description = Column(Text, nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="table_descriptions")
    target_table = relationship("TargetTable", back_populates="table_descriptions")
    table_sim_metrics = relationship("TableSimMetric", back_populates="table_description")

    # Composite index for performance
    __table_args__ = (
        {'schema': None, 'extend_existing': True, 'indexes': [{'name': 'idx_table_desc_run_table', 'columns': ['description_run_id', 'target_table_id']}]},
    )

# Table: column_description
class ColumnDescription(Base):
    """
    TODO: Describe the purpose of the column_description table (e.g., stores LLM-generated descriptions for columns of a target database).
    """
    __tablename__ = 'column_description'
    # TODO: Unique identifier for column description
    id = Column(Integer, primary_key=True)
    # TODO: Reference to description run (run number and config)
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False, index=True)
    # TODO: Reference to the target column being described
    target_column_id = Column(Integer, ForeignKey('target_columns.id'), nullable=False, index=True)
    # TODO: Describe the LLM-generated description for the column
    description = Column(Text, nullable=False)

    # Relationships
    description_run = relationship("DescriptionRun", back_populates="column_descriptions")
    target_column = relationship("TargetColumn", back_populates="column_descriptions")
    column_sim_metrics = relationship("ColumnSimMetric", back_populates="column_description")

    # Composite index for performance
    __table_args__ = (
        {'schema': None, 'extend_existing': True, 'indexes': [{'name': 'idx_column_desc_run_column', 'columns': ['description_run_id', 'target_column_id']}]},
    )

# Table: table_sim_metric
class TableSimMetric(Base):
    """
    TODO: Describe the purpose of the table_sim_metric table (e.g., stores similarity metrics for table descriptions).
    """
    __tablename__ = 'table_sim_metric'
    # TODO: Unique identifier for table similarity metric
    id = Column(Integer, primary_key=True)
    # TODO: Reference to table description
    table_description_id = Column(Integer, ForeignKey('table_description.id'), nullable=False)
    # TODO: Describe the similarity score for the table description
    score = Column(Float, nullable=False)

    # Relationship
    table_description = relationship("TableDescription", back_populates="table_sim_metrics")
    sim_scores = relationship("SimScores", back_populates="table_sim_metric")

# Table: column_sim_metric
class ColumnSimMetric(Base):
    """
    TODO: Describe the purpose of the column_sim_metric table (e.g., stores similarity metrics for column descriptions).
    """
    __tablename__ = 'column_sim_metric'
    # TODO: Unique identifier for column similarity metric
    id = Column(Integer, primary_key=True)
    # TODO: Reference to column description
    column_description_id = Column(Integer, ForeignKey('column_description.id'), nullable=False)
    # TODO: Describe the similarity score for the column description
    score = Column(Float, nullable=False)

    # Relationship
    column_description = relationship("ColumnDescription", back_populates="column_sim_metrics")
    sim_scores = relationship("SimScores", back_populates="column_sim_metric")

# Table: sim_scores
class SimScores(Base):
    """
    TODO: Describe the purpose of the sim_scores table (e.g., stores similarity scores for queries and metrics).
    """
    __tablename__ = 'sim_scores'
    # TODO: Unique identifier for similarity score
    id = Column(Integer, primary_key=True)
    # TODO: Reference to similarity metric
    sim_metric_id = Column(Integer, ForeignKey('sim_metric.id'), nullable=False)
    # TODO: Reference to table similarity metric
    table_sim_metric_id = Column(Integer, ForeignKey('table_sim_metric.id'), nullable=False)
    # TODO: Reference to column similarity metric
    column_sim_metric_id = Column(Integer, ForeignKey('column_sim_metric.id'), nullable=False)
    # TODO: Reference to natural language query
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)

    # Relationships
    sim_metric = relationship("SimMetric", back_populates="sim_scores")
    table_sim_metric = relationship("TableSimMetric", back_populates="sim_scores")
    column_sim_metric = relationship("ColumnSimMetric", back_populates="sim_scores")
    nlq = relationship("NLQ", back_populates="sim_scores")

# Table: selection_process
class SelectionProcess(Base):
    """
    TODO: Describe the purpose of the selection_process table (e.g., stores descriptions of selection processes for SQL generation).
    """
    __tablename__ = 'selection_process'
    # TODO: Unique identifier for selection process
    id = Column(Integer, primary_key=True)
    # TODO: Describe the selection process (e.g., method used to select SQL output)
    description = Column(Text, nullable=False)

    # Relationship
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="selection_process")

# Table: sql_gen_config
class SQLGenConfig(Base):
    """
    TODO: Describe the purpose of the sql_gen_config table (e.g., stores configurations for SQL generation).
    """
    __tablename__ = 'sql_gen_config'
    # TODO: Unique identifier for SQL generation configuration
    id = Column(Integer, primary_key=True)
    # TODO: Reference to SQL generation prompt
    prompt_id = Column(Integer, ForeignKey('sql_gen_prompt.id'), nullable=False)
    # TODO: Reference to large language model
    llm_id = Column(Integer, ForeignKey('llm.id'), nullable=False)
    # TODO: Describe model parameters (e.g., temperature, max_tokens)
    model_params = Column(JSONB, nullable=False)

    # Relationships
    prompt = relationship("SQLGenPrompt", back_populates="sql_gen_configs")
    llm = relationship("LLM", back_populates="sql_gen_configs")
    sql_gen_metrics = relationship("SQLGenMetrics", back_populates="sql_gen_config")

# Table: sql_gen_metrics
class SQLGenMetrics(Base):
    """
    TODO: Describe the purpose of the sql_gen_metrics table (e.g., stores metrics for SQL generation experiments).
    """
    __tablename__ = 'sql_gen_metrics'
    # TODO: Unique identifier for SQL generation metrics
    id = Column(Integer, primary_key=True)
    # TODO: Reference to natural language query
    nlq_id = Column(Integer, ForeignKey('nlq.id'), nullable=False)
    # TODO: Reference to SQL generation configuration
    sql_gen_config_id = Column(Integer, ForeignKey('sql_gen_config.id'), nullable=False)
    # TODO: Reference to description run
    description_run_id = Column(Integer, ForeignKey('description_run.id'), nullable=False)
    # TODO: Reference to selection process
    selection_process_id = Column(Integer, ForeignKey('selection_process.id'), nullable=False)
    # TODO: Describe the metrics (e.g., execution accuracy, other metrics)
    metrics = Column(JSONB, nullable=False)

    # Relationships
    nlq = relationship("NLQ", back_populates="sql_gen_metrics")
    sql_gen_config = relationship("SQLGenConfig", back_populates="sql_gen_metrics")
    description_run = relationship("DescriptionRun", back_populates="sql_gen_metrics")
    selection_process = relationship("SelectionProcess", back_populates="sql_gen_metrics")

    # Composite index for performance
    __table_args__ = (
        {'schema': None, 'extend_existing': True, 'indexes': [{'name': 'idx_sql_gen_metrics_keys', 'columns': ['nlq_id', 'sql_gen_config_id', 'description_run_id', 'selection_process_id']}]},
    )

# Example: Create tables in the database
if __name__ == "__main__":
    # Connection string (adjust as needed)
    engine = create_engine("postgresql://postgres:mysecretpassword@postgres:5432/mydb")
    # Create all tables
    Base.metadata.create_all(engine)
    print("Tables created successfully.")