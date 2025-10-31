CREATE OR REPLACE FUNCTION set_description_run_value()
RETURNS TRIGGER AS $$
BEGIN
    NEW.run = (
        SELECT COALESCE(MAX(run), 0) + 1
        FROM description_run
        WHERE description_generation_config_id = NEW.description_generation_config_id
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
