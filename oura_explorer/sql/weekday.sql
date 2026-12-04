-- One sleep measure's nights with the day of the week each starts on (Monday is 1),
-- in date order.
SELECT
    night,
    start_day AS day,
    value
FROM measures
JOIN night_times USING (night)
WHERE measure = $measure
ORDER BY night;
