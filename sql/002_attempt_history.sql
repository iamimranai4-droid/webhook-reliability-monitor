ALTER TABLE delivery_attempts
    ADD COLUMN IF NOT EXISTS lease_token uuid,
    ADD COLUMN IF NOT EXISTS duration_ms int CHECK (duration_ms >= 0);