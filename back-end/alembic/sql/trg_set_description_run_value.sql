
-- Drop the trigger first to make the script re-runnable
DROP TRIGGER IF EXISTS trg_set_description_run_value ON description_run;

CREATE TRIGGER trg_set_description_run_value
BEFORE INSERT ON description_run
FOR EACH ROW
EXECUTE FUNCTION set_description_run_value();