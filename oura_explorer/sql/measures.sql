-- The 10 sleep measures as one row per night and measure, so a query picks a measure
-- by name with a parameter rather than by building its own text.
CREATE VIEW measures AS
UNPIVOT (
    SELECT
        night,
        rem_min,
        asleep_min,
        deep_min,
        average_hrv,
        lowest_heart_rate,
        average_heart_rate,
        latency_min,
        wake_h,
        sleep_score,
        efficiency
    FROM nightly
)
ON COLUMNS(* EXCLUDE (night))
INTO NAME measure VALUE value;
