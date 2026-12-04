-- The weekly averages of one sleep measure. A week runs Monday to Sunday and is dated
-- by its Sunday.
SELECT
    date_trunc('week', night) + INTERVAL 6 DAY AS week,
    avg(value) AS average
FROM measures
WHERE measure = $measure
GROUP BY week
ORDER BY week;
