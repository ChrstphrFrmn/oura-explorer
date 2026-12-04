-- The monthly averages of one sleep measure, each month dated by its first day.
SELECT
    date_trunc('month', night) AS month,
    avg(value) AS average
FROM measures
WHERE measure = $measure
GROUP BY month
ORDER BY month;
