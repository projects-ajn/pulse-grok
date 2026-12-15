SET max_parallel_workers_per_gather = 0;

EXPLAIN (ANALYZE, BUFFERS)
SELECT city, count(*) AS n, round(avg(temp_c)::numeric, 2) AS avg_temp_c
FROM readings
GROUP BY city
ORDER BY city;
