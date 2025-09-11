CREATE OR REPLACE FUNCTION set_description_run_value()
RETURNS TRIGGER AS $$
BEGIN
    NEW.run = (
        SELECT COALESCE(MAX(run), 0) + 1
        FROM description_run
        WHERE descr_gen_config_id = NEW.descr_gen_config_id
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
