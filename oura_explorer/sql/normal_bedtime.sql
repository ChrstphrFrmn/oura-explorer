-- The person's normal bedtime as of a night ($last): the latest night's up to then, in
-- hours after noon.
SELECT normal_bed_h
FROM nightly
WHERE normal_bed_h IS NOT NULL AND night <= $last
ORDER BY night DESC
LIMIT 1;
