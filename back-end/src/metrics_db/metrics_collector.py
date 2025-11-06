from typing import Optional

from sqlalchemy.orm import Session # Import Session for type hinting
from sqlalchemy.sql.expression import Executable
from sqlalchemy.engine import Result

from metrics_db.models import *
from metrics_db.utils import get_current_hardware_info

from utils.configs import chroma_db_config, llm_config, ollama_config
from prompts_and_queries.description_generation_prompts import DESCRIPTION_GENERATION_PROMPT
from prompts_and_queries.sql_gen_prompts import SQL_GEN_PROMPT
from prompts_and_queries.nlq_and_gs import nlq_and_gold_standard_sql

class MetricsCollector:
    """A class to collect metrics data.
    Methods in this class operate on a database session provided by an external manager,
    such as FastAPI's dependency injection system.
    """
    MODEL_CLASSES = [
        TargetTable, TargetColumn, Hardware, LLM, EmbeddingModel, SimMetric, NLQ,
        DescriptionGenerationPrompt, SQLGenPrompt, DescriptionGenerationConfig, DescriptionRun, TableDescription,
        ColumnDescription, TableSimScore, ColumnSimScore, SelectionProcess,
        SQLGenConfig, SQLGenMetrics
    ]

    # __init__ and get_session are removed. The class is now stateless.

    def get_or_create_target_table(self, db: Session, name: str) -> int:
        """Get or create a target table by name using the provided session."""
        table = db.query(TargetTable).filter_by(name=name).first()
        if not table:
            table = TargetTable(name=name)
            db.add(table)
            db.flush()
        return table.id

    def get_or_create_hardware_info(self, db: Session, cpu_type : str, cpu_cores: int, cpu_architecture: str, physical_ram_mb: int) -> tuple[int,bool]:
        """Get or create a hardware configuration using the provided session."""
        new = False
        hardware = db.query(Hardware).filter_by(
            cpu_type=cpu_type,
            cpu_cores=cpu_cores,
            cpu_architecture=cpu_architecture,
            physical_ram_mb=physical_ram_mb).first()
        if not hardware:
            new = True
            hardware = Hardware( 
            cpu_type=cpu_type,
            cpu_cores=cpu_cores,
            cpu_architecture=cpu_architecture,
            physical_ram_mb=physical_ram_mb)
            db.add(hardware)
            db.flush()
        return hardware.id,new
    
    def get_or_create_model_params(self, db: Session, model_params: dict) -> tuple[int,bool]:
        """Get or create model parameters using the provided session."""
        new = False
        model_params_entry = db.query(ModelParameters).filter_by(**model_params).first()
        if not model_params_entry:
            new = True
            model_params_entry = ModelParameters(**model_params)
            db.add(model_params_entry)
            db.flush()
        return model_params_entry.id,new

    def get_or_create_llm(self, db: Session, model_name: str) -> int:
        """Get or create an LLM entry by model name."""
        llm = db.query(LLM).filter_by(model_name=model_name).first()
        if not llm:
            llm = LLM(model_name=model_name)
            db.add(llm)
            db.flush()
        return llm.id

    def get_or_create_embedding_model(self, db: Session, model_name: str) -> int:
        """Get or create an embedding model entry by model name."""
        embedding_model = db.query(EmbeddingModel).filter_by(model_name=model_name).first()
        if not embedding_model:
            embedding_model = EmbeddingModel(model_name=model_name)
            db.add(embedding_model)
            db.flush()
        return embedding_model.id

    def get_or_create_sim_metric(self, db: Session, metric: str = chroma_db_config["hnsw"]["space"]) -> int:
        """Get or create a similarity metric by name."""
        sim_metric = db.query(SimMetric).filter_by(name=metric).first()
        if not sim_metric:
            sim_metric = SimMetric(name=metric)
            db.add(sim_metric)
            db.flush()
        return sim_metric.id

    def get_or_create_nlq(self, db: Session, query: str, gold_standard_sql: str) -> int:
        """Get or create a natural language query (NLQ) entry."""
        nlq = db.query(NLQ).filter_by(query=query, gold_standard_sql=gold_standard_sql).first()
        if not nlq:
            nlq = NLQ(query=query, gold_standard_sql=gold_standard_sql)
            db.add(nlq)
            db.flush()
        return nlq.id

    def get_or_create_description_generation_prompt(self, db: Session, prompt_text: str = DESCRIPTION_GENERATION_PROMPT) -> int:
        """Get or create a description generation prompt."""
        prompt = db.query(DescriptionGenerationPrompt).filter_by(prompt=prompt_text).first()
        if not prompt:
            prompt = DescriptionGenerationPrompt(prompt=prompt_text)
            db.add(prompt)
            db.flush()
        return prompt.id

    def get_or_create_sql_gen_prompt(self, db: Session, prompt_text: str = SQL_GEN_PROMPT) -> int:
        """Get or create an SQL generation prompt."""
        prompt = db.query(SQLGenPrompt).filter_by(prompt=prompt_text).first()
        if not prompt:
            prompt = SQLGenPrompt(prompt=prompt_text)
            db.add(prompt)
            db.flush()
        return prompt.id

    def get_or_create_selection_process(self, db: Session, description: str) -> int:
        """Get or create a selection process description."""
        selection_process = db.query(SelectionProcess).filter_by(description=description).first()
        if not selection_process:
            selection_process = SelectionProcess(description=description)
            db.add(selection_process)
            db.flush()
        return selection_process.id

    def get_or_create_target_column(self, db: Session, table_id: int, name: str) -> int:
        """Get or create a target column by table ID and name."""
        target_column = db.query(TargetColumn).filter_by(table_id=table_id, name=name).first()
        if not target_column:
            target_column = TargetColumn(table_id=table_id, name=name)
            db.add(target_column)
            db.flush()
        return target_column.id

    def get_or_create_description_generation_config(self, db: Session, hw_id: int, prompt_id: int, llm_id: int, model_params_id: int, description_generation_method_id: int) -> int:
        """Get or create a description generation configuration."""
        description_generation_config = db.query(DescriptionGenerationConfig).filter_by(
            hw_id=hw_id, prompt_id=prompt_id, llm_id=llm_id,
            model_params_id=model_params_id, description_generation_method_id=description_generation_method_id
        ).first()
        if not description_generation_config:
            description_generation_config = DescriptionGenerationConfig(
                hw_id=hw_id, prompt_id=prompt_id, llm_id=llm_id,
                model_params_id=model_params_id, description_generation_method_id=description_generation_method_id
            )
            db.add(description_generation_config)
            db.flush()
        return description_generation_config.id

    def get_or_create_description_run(self, db: Session, description_generation_config_id: int,  hallucinated_columns: int, run_number: int = 1, hallucinated_tables: int = 0) -> int:
        """Get or create a description run."""
        description_run = db.query(DescriptionRun).filter_by(
            run=run_number, description_generation_config_id=description_generation_config_id
        ).first()
        if not description_run:
            description_run = DescriptionRun(
                description_generation_config_id=description_generation_config_id,
                hallucinated_columns=hallucinated_columns,
                hallucinated_tables=hallucinated_tables
            )
            db.add(description_run)
            db.flush()
        return description_run.id

    def get_or_create_table_description(self, db: Session, description_run_id: int, target_table_id: int, table_description_text: str) -> int:
        """Get or create a table description."""
        table_description = db.query(TableDescription).filter_by(
            description_run_id=description_run_id, target_table_id=target_table_id
        ).first()
        if not table_description:
            table_description = TableDescription(
                description_run_id=description_run_id,
                target_table_id=target_table_id,
                table_description=table_description_text
            )
            db.add(table_description)
            db.flush()
        return table_description.id

    def get_or_create_column_description(self, db: Session, description_run_id: int, target_column_id: int, column_description_text: str) -> int:
        """Get or create a column description."""
        column_description = db.query(ColumnDescription).filter_by(
            description_run_id=description_run_id, target_column_id=target_column_id
        ).first()
        if not column_description:
            column_description = ColumnDescription(
                description_run_id=description_run_id,
                target_column_id=target_column_id,
                column_description=column_description_text
            )
            db.add(column_description)
            db.flush()
        return column_description.id

    def get_or_create_table_sim_score(self, db: Session, table_description_id: int, score: float, sim_metric_id: int, nlq_id: int ) -> int:
        """Get or create a table similarity score."""
        table_sim_score = db.query(TableSimScore).filter_by(
            table_description_id=table_description_id, sim_metric_id=sim_metric_id, nlq_id=nlq_id
        ).first()
        if not table_sim_score:
            table_sim_score = TableSimScore(
                table_description_id=table_description_id, score=score,
                sim_metric_id=sim_metric_id, nlq_id=nlq_id
            )
            db.add(table_sim_score)
            db.flush()
        return table_sim_score.id

    def get_or_create_column_sim_score(self, db: Session, column_description_id: int, score: float, sim_metric_id: int, nlq_id: int) -> int:
        """Get or create a column similarity score."""
        column_sim_score = db.query(ColumnSimScore).filter_by(
            column_description_id=column_description_id, sim_metric_id=sim_metric_id, nlq_id=nlq_id
        ).first()
        if not column_sim_score:
            column_sim_score = ColumnSimScore(
                column_description_id=column_description_id, score=score,
                sim_metric_id=sim_metric_id, nlq_id=nlq_id
            )
            db.add(column_sim_score)
            db.flush()
        return column_sim_score.id

    def get_or_create_sql_gen_config(self, db: Session, prompt_id: int, llm_id: int, model_params_id: int) -> int:
        """Get or create an SQL generation configuration."""
        sql_gen_config = db.query(SQLGenConfig).filter_by(
            prompt_id=prompt_id, llm_id=llm_id, model_params_id=model_params_id
        ).first()
        if not sql_gen_config:
            sql_gen_config = SQLGenConfig(prompt_id=prompt_id, llm_id=llm_id, model_params_id=model_params_id)
            db.add(sql_gen_config)
            db.flush()
        return sql_gen_config.id

    def get_or_create_sql_gen_metrics(self, db: Session, nlq_id: int, sql_gen_config_id: int, description_run_id: int, selection_process_id: int, generated_sql: str, metrics: dict) -> int:
        """Get or create SQL generation metrics."""
        sql_gen_metrics = db.query(SQLGenMetrics).filter_by(
            nlq_id=nlq_id, sql_gen_config_id=sql_gen_config_id,
            description_run_id=description_run_id, selection_process_id=selection_process_id,
            generated_sql=generated_sql, metrics=metrics
        ).first()
        if not sql_gen_metrics:
            sql_gen_metrics = SQLGenMetrics(
                nlq_id=nlq_id, sql_gen_config_id=sql_gen_config_id,
                description_run_id=description_run_id, selection_process_id=selection_process_id,
                generated_sql=generated_sql, metrics=metrics
            )
            db.add(sql_gen_metrics)
            db.flush()
        return sql_gen_metrics.id
        
    def create_target_tables_and_columns(self, db: Session, db_tables_and_columns: dict) -> None:
        """Create target tables and columns using the provided session."""
        for table_name, table_info in db_tables_and_columns.items():
            table_id = self.get_or_create_target_table(db, table_name)
            for column_name in table_info["columns"].keys():
                self.get_or_create_target_column(db, table_id, column_name)

    def create_nlq_entries(self, db: Session, nlq_data: list = nlq_and_gold_standard_sql) -> None:
        """Create NLQ entries using the provided session."""
        for pair in nlq_data:
            self.get_or_create_nlq(db, pair[0], pair[1])

    def execute_query(self, db: Session, query: Executable) -> Result:
        """Execute a query and return the result."""
        result = db.execute(query)
        return result