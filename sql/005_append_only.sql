CREATE OR REPLACE FUNCTION forbid_history_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- Only the test suite turns this on, to empty its own test database.
    IF TG_OP = 'TRUNCATE' AND current_setting('app.allow_truncate', true) = 'on' THEN
        RETURN NULL;
    END IF;
    RAISE EXCEPTION '% on % is not allowed: this record is permanent', TG_OP, TG_TABLE_NAME;
END
$$;

CREATE OR REPLACE TRIGGER attempts_are_permanent
    BEFORE UPDATE OR DELETE ON delivery_attempts
    FOR EACH ROW EXECUTE FUNCTION forbid_history_change();
CREATE OR REPLACE TRIGGER attempts_no_truncate
    BEFORE TRUNCATE ON delivery_attempts
    FOR EACH STATEMENT EXECUTE FUNCTION forbid_history_change();

CREATE OR REPLACE TRIGGER audit_is_permanent
    BEFORE UPDATE OR DELETE ON replay_audit
    FOR EACH ROW EXECUTE FUNCTION forbid_history_change();
CREATE OR REPLACE TRIGGER audit_no_truncate
    BEFORE TRUNCATE ON replay_audit
    FOR EACH STATEMENT EXECUTE FUNCTION forbid_history_change();

-- What the sender sent is never rewritten. Status and counters may still change.
CREATE OR REPLACE TRIGGER original_event_is_permanent
    BEFORE UPDATE ON webhook_events
    FOR EACH ROW
    WHEN ((OLD.source, OLD.event_id, OLD.payload, OLD.payload_hash)
          IS DISTINCT FROM (NEW.source, NEW.event_id, NEW.payload, NEW.payload_hash))
    EXECUTE FUNCTION forbid_history_change();