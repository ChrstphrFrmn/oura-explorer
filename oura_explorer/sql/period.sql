-- Page 2: each sleep measure's average night from one date to another (both counted),
-- the nights it has a value on, and how many nights the period holds in all.
WITH picked AS (
    SELECT
        measure,
        value
    FROM measures
    WHERE night BETWEEN $start AND $end
)

SELECT
    measure,
    avg(value) AS average,
    count(*) AS nights,
    (SELECT count(*) FROM nightly WHERE night BETWEEN $start AND $end) AS period_nights
FROM picked
GROUP BY measure;
