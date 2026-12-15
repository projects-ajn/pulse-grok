INSERT INTO readings (city, observed_at, ingested_at, temp_c, wind_kmh)
SELECT c,
       ts,
       ts + interval '5 minutes',
       round((random() * 30 - 15)::numeric, 1),
       round((random() * 40)::numeric, 1)
FROM unnest(ARRAY['toronto', 'montreal', 'vancouver', 'calgary', 'halifax']) AS c,
     generate_series(timestamptz '2024-01-01 00:00+00',
                     timestamptz '2025-12-31 23:00+00',
                     interval '15 minutes') AS ts;

ANALYZE readings;
