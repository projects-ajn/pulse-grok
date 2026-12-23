SET 'execution.runtime-mode' = 'streaming';

CREATE TABLE readings_cdc (
  op STRING,
  after ROW<id BIGINT, city STRING, temp_c DOUBLE, wind_kmh DOUBLE>
) WITH (
  'connector' = 'kafka',
  'topic' = 'pulse.public.readings',
  'properties.bootstrap.servers' = 'kafka:19092',
  'properties.group.id' = 'flink-pulse',
  'scan.startup.mode' = 'earliest-offset',
  'format' = 'json',
  'json.ignore-parse-errors' = 'true'
);

CREATE TABLE city_counts (
  city STRING,
  changes BIGINT,
  avg_temp_c DOUBLE,
  PRIMARY KEY (city) NOT ENFORCED
) WITH (
  'connector' = 'print'
);

INSERT INTO city_counts
SELECT after.city AS city, COUNT(*) AS changes, AVG(after.temp_c) AS avg_temp_c
FROM readings_cdc
WHERE op <> 'd' AND after.city IS NOT NULL
GROUP BY after.city;
