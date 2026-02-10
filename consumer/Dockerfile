FROM apache/flink:1.18.1-scala_2.12-java11
COPY lib/*.jar /opt/flink/lib/

# Install Python and pip
RUN apt-get update && apt-get install -y python3 python3-pip && \
    ln -sf /usr/bin/python3 /usr/bin/python && \
    pip install --upgrade pip

# Install required Python packages
COPY requirements.txt /opt/requirements.txt
RUN pip install -r /opt/requirements.txt

# Copy Flink Kafka connector
COPY lib/flink-sql-connector-kafka-3.1.0-1.18.jar /opt/flink/lib/
COPY lib/flink-connector-kafka-3.1.0-1.18.jar /opt/flink/lib/

# Copy the consumer job
COPY job/consumer.py /opt/job/consumer.py

# Set working directory
WORKDIR /opt/job

# Clean up unnecessary files
RUN apt-get clean && rm -rf /var/lib/apt/lists/*

# Run the PyFlink job
CMD ["flink", "run", "-py", "consumer.py"]

