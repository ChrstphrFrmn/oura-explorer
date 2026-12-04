-- The usual range of one sleep measure: the middle half of the nights.
SELECT
    quantile_cont(value, 0.25) AS low,
    quantile_cont(value, 0.75) AS high
FROM measures
WHERE measure = $measure;
