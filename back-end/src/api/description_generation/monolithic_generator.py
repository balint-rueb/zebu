from api.description_generation.base_description_generator import BaseDescriptionGenerator
from typing import Any, Dict, Tuple
import logging
import json
from string import Template
import requests

from sqlalchemy.orm import Session

from repositories import metrics_collector

from metrics_db.models import DescriptionRun, RunErrorLog

logger = logging.getLogger(__name__)

class MonolithicGenerator(BaseDescriptionGenerator):
    """
    A generator that creates descriptions for a table and all its columns at once.
    It logs detailed metrics into the 'DescriptionRun' and 'RunErrorLog' tables,
    categorizing failures by type (request, non-JSON, malformed) and tracking
    omissions and hallucinations.
    """

    def __init__(self, config):
        super().__init__(config)
        self.PROMPT = config.prompt.prompt
        logger.info(f"Using prompt ID {config.prompt_id}: {self.PROMPT}")
        self.model = config.llm.model_name
        self.model_params = config.model_parameters.to_dict()
        logger.info("Created MonolithicGenerator")
    
    def generate(self, 
                 json_schema: Dict[str, Any], 
                 db_session: Session,
                 run: DescriptionRun
                 )-> Tuple[Dict[str, Any], DescriptionRun]:
        """
        Generates descriptions table wise and calculates metrics.
        
        :param json_schema: The database schema to describe.
        :param db_session: The session to store results in.
        :param run: The DescriptionRun object to update with metrics.
        """
        run_id = run.id
        
        # Iterate over each table in the schema
        for table_name, table_data in json_schema.items():
            
            # --- Per-Table Setup ---
            logger.info(f"Processing table: {table_name}")
            expected_cols = set(json_schema[table_name]["columns"].keys())
            num_expected_cols = len(expected_cols)
            found_cols = set()
            llm_output_str = "" # Initialize for use in error logs
            
            table_id = metrics_collector.get_or_create_target_table(db_session, table_name)
            table_data["table_name"] = table_name
            prompt = Template(self.PROMPT).substitute(TABLE_SCHEMA=json.dumps(table_data, indent=4))
            
            payload={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": self.model_params
            }
            logger.info(f"Sending request to LLM for table '{table_name}'")
            
            try:
                # --- STAGE 1: Get and parse the response ---
                response = requests.post(
                    "http://ollama:11434/api/generate",
                    json=payload,
                    timeout=60 
                )
                response.raise_for_status() # Catches HTTP 4xx/5xx errors
                
                llm_output_str = response.json().get("response", "{}")
                description = json.loads(llm_output_str)

                # --- STAGE 2: Granular Validation ---
                # We check each main component (table_desc, columns) independently.

                # --- 2a. Check Table Description ---
                if "table_description" not in description:
                    # BUCKET 4: Malformed Response (Table-level)
                    logger.warning(f"JSON for '{table_name}' missing 'table_description' key.")
                    run.malformed_response_tables += 1
                    error_log = RunErrorLog(
                        run_id=run.id,
                        table_name=table_name,
                        column_name=None,
                        error_type="KeyError",
                        details=f"JSON missing 'table_description' key. Raw Output: {llm_output_str}"
                    )
                    db_session.add(error_log)
                else:
                    # Key exists, now check for Omission
                    table_desc = description["table_description"]
                    if not table_desc: # Checks for None or ""
                        # BUCKET 1: Omission (Table-level)
                        logger.warning(f"LLM forgot 'table_description' (empty value) for '{table_name}'.")
                        run.forgotten_tables += 1
                    
                    table_desc = table_desc or ""
                    json_schema[table_name]["description"] = table_desc
                    table_description_id = metrics_collector.get_or_create_table_description(
                        db_session, run_id, table_id, table_desc
                    )
                    json_schema[table_name]["description_id"] = table_description_id

                # --- 2b. Check Columns List (Independently) ---
                if "columns" not in description:
                    # BUCKET 4: Malformed Response (Table-level)
                    logger.error(f"JSON for '{table_name}' missing 'columns' key. Cannot process columns.")
                    run.malformed_response_columns += num_expected_cols
                    error_log = RunErrorLog(
                        run_id=run.id,
                        table_name=table_name,
                        column_name=None,
                        error_type="KeyError",
                        details=f"JSON missing 'columns' key. All columns for this table lost. Raw Output: {llm_output_str}"
                    )
                    db_session.add(error_log)
                    continue # Skip to the next TABLE (no columns to process)

                elif not isinstance(description["columns"], list):
                    # BUCKET 4: Malformed Response (Table-level)
                    logger.error(f"JSON for '{table_name}' 'columns' key is not a list. Cannot process columns.")
                    run.malformed_response_columns += num_expected_cols
                    error_log = RunErrorLog(
                        run_id=run.id,
                        table_name=table_name,
                        column_name=None,
                        error_type="TypeError",
                        details=f"JSON 'columns' key is not a list. All columns for this table lost. Raw Output: {llm_output_str}"
                    )
                    db_session.add(error_log)
                    continue # Skip to the next TABLE (no columns to process)

                # --- 2c. Process Columns (Individually) ---
                # We are here, so description["columns"] exists and is a list.
                for col_data in description["columns"]:
                    try:
                        # This 'try' block handles PER-COLUMN failures
                        col_name = col_data["column_name"]
                        
                        if col_name in expected_cols:
                            found_cols.add(col_name) # Mark as structurally found
                            
                            col_id = metrics_collector.get_or_create_target_column(db_session, table_id, col_name)
                            
                            # 3. Check column description
                            col_desc = col_data["column_description"]

                            if not col_desc:
                                # BUCKET 1: Omission (Column-level)
                                logger.warning(f"LLM provided an empty description for column '{col_name}'.")
                                run.forgotten_columns += 1
                            
                            col_desc = col_desc or ""
                            column_description_id = metrics_collector.get_or_create_column_description(db_session, run_id, col_id, col_desc)
                            
                            json_schema[table_name]["columns"][col_name]["description"] = col_desc
                            json_schema[table_name]["columns"][col_name]["description_id"] = column_description_id
                            
                            # --- 4. Check Foreign Key Description (Optional) ---
                            # Ground truth: Does a foreign key exist in our *input* schema?
                            has_ground_truth_fk = "foreign_key" in json_schema[table_name]["columns"][col_name]
                            
                            # LLM output: Did the LLM provide an FK description?
                            # .get() is used here because this key is *truly* optional in the LLM's output.
                            llm_fk_desc = col_data.get("foreign_key_description") or ""
                            
                            if has_ground_truth_fk:
                                # A. FK *exists*. We expect a description.
                                if not llm_fk_desc:
                                    # OMISSION: LLM forgot to describe an existing FK.
                                    logger.warning(f"LLM forgot FK description for {table_name}.{col_name}")
                                    run.forgotten_fk_description += 1
                                else:
                                    # HAPPY PATH (True Positive): We got the description.
                                    json_schema[table_name]["columns"][col_name]["foreign_key_info"] = llm_fk_desc
                            else:
                                # B. FK *does not* exist. We expect *no* description.
                                if llm_fk_desc:
                                    # HALLUCINATION: LLM invented a description for a non-existent FK.
                                    logger.warning(f"LLM hallucinated FK description for {table_name}.{col_name}")
                                    run.hallucinated_fk_description += 1
                                    # We do not save this hallucinated data
                                else:
                                    # HAPPY PATH (True Negative): No FK, no description.
                                    pass
                        
                        else:
                            # BUCKET 1b: Hallucination
                            logger.warning(f"LLM hallucinated column '{col_name}' for table '{table_name}'.")
                            run.hallucinated_columns += 1

                    except (TypeError, KeyError, AttributeError) as e:
                        # BUCKET 4: Malformed Response (Column-level)
                        logger.warning(f"Skipping malformed column data in '{table_name}': {col_data}. Error: {e}")
                        run.malformed_response_columns += 1 # Increment by 1
                        
                        error_log = RunErrorLog(
                            run_id=run.id,
                            table_name=table_name,
                            column_name=col_data.get("column_name", "unknown"), # Try to get the name
                            error_type=type(e).__name__,
                            details=f"Malformed column entry. Error: {e}. Raw data: {col_data}"
                        )
                        db_session.add(error_log)
                        # We 'continue' to the next *COLUMN*
                        continue 

                # --- 2d. Find Structurally Omitted Columns ---
                forgotten_cols = expected_cols - found_cols
                if forgotten_cols:
                    logger.warning(f"LLM forgot {len(forgotten_cols)} columns (omitted from list) for table '{table_name}': {list(forgotten_cols)}")
                    run.forgotten_columns += len(forgotten_cols)

            # --- BUCKET 2: Request Failure ---
            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed for table '{table_name}': {e}")
                
                run.request_failure_tables += 1
                run.request_failure_columns += num_expected_cols
                
                error_log = RunErrorLog(
                    run_id=run.id,
                    table_name=table_name,
                    column_name=None, # This was a table-level failure
                    error_type=type(e).__name__,
                    details=str(e)
                )
                db_session.add(error_log)
                continue # Move to the next TABLE
            
            # --- BUCKET 3: Non-JSON Response ---
            except json.JSONDecodeError as e:
                logger.error(f"Failed to decode JSON from LLM response for table '{table_name}'. Error: {e}")
                
                run.non_json_response_tables += 1
                run.non_json_response_columns += num_expected_cols
                
                error_log = RunErrorLog(
                    run_id=run.id,
                    table_name=table_name,
                    column_name=None, # This was a table-level failure
                    error_type="JSONDecodeError",
                    details=f"LLM output was not valid JSON. Error: {e}. Output: {llm_output_str[:200]}..."
                )
                db_session.add(error_log)
                continue # Move to the next TABLE

        return json_schema, run