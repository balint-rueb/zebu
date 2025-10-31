from base_description_generator import BaseDescriptionGenerator
from typing import Any, Dict
import logging
import json
from string import Template
import requests

from sqlalchemy.orm import Session

from repositories import metrics_collector

from metrics_db.models import DescriptionRun

logger = logging.getLogger(__name__)

class MonolithicGenerator(BaseDescriptionGenerator):
    """
    A generator that creates descriptions for a table and all its columns at once.
    """

    def __init__(self, config):
        super().__init__(config)
        self.PROMPT = config.prompt.prompt
        logger.info(f"Using prompt ID {config.prompt_id}: {self.PROMPT}")
        self.model = config.llm.model_name
        self.model_params = config.model_parameters.to_dict()
    
    def generate(self, 
                 json_schema: Dict[str, Any], 
                 db_session: Session, 
                 run_id: int):
        """
        Generates descriptions table wise.
        
        :param json_schema: The database schema to describe.
        :param db_session: The session to store results in.
        :param run_id: The ID for this experimental run.

        """
         # 1. Create the DescriptionRun record FIRST with initial counts of 0.
        new_run = DescriptionRun(
            description_generation_config_id=id,
            hallucinated_tables=0,  # Placeholder
            hallucinated_columns=0 # Placeholder
        )
        db_session.add(new_run)
        
        # VERY IMPORTANT: Flush the session to send the INSERT to the DB and get the new ID.
        # This does NOT commit the transaction yet.
        db_session.flush()
        run_id = new_run.id
        run_num = new_run.run 
        logger.info(f"Created new DescriptionRun with temporary ID: {run_id}")
        logger.info(f"Run number: {new_run.run}")

        hallucinated_columns_count = 0
        hallucinated_tables_count = 0

        # Iterate over each table in the schema
        for table_name, table_data in json_schema.items():
            # Pass the session to prevent creating new transactions
            table_id = metrics_collector.get_or_create_target_table(db_session,table_name)
            table_data["table_name"] = table_name
            prompt = Template(self.PROMPT).substitute(TABLE_SCHEMA=json.dumps(table_data, indent=4))
            logger.info(f"Generating description for table: {table_name}")
            payload={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options":self.model_params
            }
            logger.info(f"Sending request to LLM with payload: {payload}")
            try:
                response = requests.post(
                    "http://ollama:11434/api/generate",
                    json=payload,
                    timeout=60
                )
                response.raise_for_status()
                logger.debug(response.text)
                llm_output_str = response.json().get("response", "{}")
                logger.info(f"LLM output for table '{table_name}': {llm_output_str}")
                description = json.loads(llm_output_str)
            
                # 3. Use the new 'run_id' from the record we just created.
                table_desc = description.get("table_description", "")
                json_schema[table_name]["description"] = table_desc
                logger.info(f"Table description for '{table_name}': {table_desc}")
                # 4. Pass the 'session' object to the collector method.

                #TODO: save/collect table description id!
                table_description_id = metrics_collector.get_or_create_table_description(db_session,run_id, table_id, table_desc)

                for col_data in description.get("columns", []):
                    if not isinstance(col_data, dict) or "column_name" not in col_data:
                        continue
                    col_name = col_data["column_name"]
                    logger.info(f"Processing column '{col_name}' for table '{table_name}'")

                    #checks if the column exists in the original schema
                    if col_name in json_schema[table_name]["columns"]:
                        col_id = metrics_collector.get_or_create_target_column(db_session,table_id, col_name)
                        col_desc = col_data.get("column_description", "")
                        col_desc = col_desc if col_desc is not None else ""
                        logger.info(f"Column '{col_name}' has description '{col_desc}'")
                        metrics_collector.get_or_create_column_description(db_session,run_id, col_id, col_desc)
                        
                        # Update local schema object
                        json_schema[table_name]["columns"][col_name]["description"] = col_desc
                        json_schema[table_name]["columns"][col_name]["foreign_key_info"] = col_data.get("foreign_key_description", "")
                    else:
                        #column doesnt exist in original schema, count as hallucinated column
                        logger.warning(f"LLM hallucinated column '{col_name}' for table '{table_name}'.")
                        hallucinated_columns_count += 1
            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed for table '{table_name}': {e}")
                continue
            except json.JSONDecodeError:
                logger.error(f"Failed to decode JSON from LLM response for table '{table_name}'.")
                continue