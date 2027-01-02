-- When the delivery window started: on arrival, or at the latest replay.
-- Events already stored start their window now, so none expire by surprise.
ALTER TABLE webhook_events
    ADD COLUMN IF NOT EXISTS window_started_at timestamptz NOT NULL DEFAULT now();