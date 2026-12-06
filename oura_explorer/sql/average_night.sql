-- The average night for one sleep measure over all the nights, and over the last year,
-- 6 months and 30 days. A period is left out when the export doesn't cover all of it:
-- its days run from the first night's date to the last one's, both counted.
WITH span AS (
    SELECT
        max(night) AS last_night,
        max(night) - min(night) + 1 AS covered
    FROM nightly
),

periods (period, days) AS (
    VALUES ('All time', NULL), ('1 year', 365), ('6 months', 183), ('30 days', 30)
)

SELECT
    p.period,
    avg(m.value) AS average
FROM periods AS p
CROSS JOIN span AS s
INNER JOIN measures AS m
    ON
        m.measure = $measure
        AND (p.days IS NULL OR m.night > s.last_night - to_days(p.days))
WHERE p.days IS NULL OR s.covered >= p.days
GROUP BY p.period, p.days
ORDER BY p.days DESC NULLS FIRST;
