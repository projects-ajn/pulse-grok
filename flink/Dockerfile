FROM flink:2.3.1
USER root
ADD https://repo1.maven.org/maven2/org/apache/flink/flink-sql-connector-kafka/5.1.0-2.3/flink-sql-connector-kafka-5.1.0-2.3.jar /opt/flink/lib/
RUN chmod 644 /opt/flink/lib/flink-sql-connector-kafka-5.1.0-2.3.jar
USER flink
