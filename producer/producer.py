import json
import zstandard as zstd
import time
import io
import os
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

# Settings
FILE = os.getenv("DATA_FILE", "/data/default.zst")
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
TOPIC = os.getenv("TOPIC", "reddit_comments")
REPLAY_SPEED = float(os.getenv("REPLAY_SPEED", 1))


# Kafka setup
while True:
    try:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode("utf-8")
        )
        print("✅ Connected to Kafka!")
        break
    except NoBrokersAvailable:
        print("❌ Kafka not ready, retrying in 5 seconds...")
        time.sleep(5)

def stream_with_timestamp():
    dctx = zstd.ZstdDecompressor()
    with open(FILE, "rb") as f:
        reader = io.TextIOWrapper(dctx.stream_reader(f), encoding="utf-8")
        previous_utc = None

        for line in reader:
            line = line.strip()
            if not line:
                continue

            try:
                data = json.loads(line)
                created_utc = data.get("created_utc")
                if not created_utc or "body" not in data:
                    continue

                if previous_utc is None:
                    previous_utc = created_utc
                else:
                    delta = created_utc - previous_utc
                    time.sleep(max(0, delta / REPLAY_SPEED))
                    previous_utc = created_utc

                producer.send(TOPIC, value=data)

            except Exception as e:
                print("⚠️ Error:", e)

if __name__ == "__main__":
    stream_with_timestamp()
