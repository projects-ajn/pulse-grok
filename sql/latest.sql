SET max_parallel_workers_per_gather = 0;

EXPLAIN (ANALYZE, BUFFERS)
SELECT city, observed_at, temp_c, wind_kmh
FROM readings
WHERE city = 'toronto'
ORDER BY observed_at DESC
LIMIT 1;
