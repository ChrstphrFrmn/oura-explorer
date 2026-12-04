-- The lowest heart rate that counts as hard: 80% of the person's top heart rate, the
-- level only the top 0.5% of their imported readings reach. NULL without a watch.
SELECT ceil(0.8 * quantile_cont(bpm, 0.995)) AS hard_bpm
FROM imported_heart_rate;
