from pyflink.datastream import StreamExecutionEnvironment, MapFunction
from pyflink.datastream.connectors import KafkaSource
from pyflink.datastream.connectors.kafka import KafkaOffsetsInitializer
from pyflink.common.serialization import SimpleStringSchema
from pyflink.common import WatermarkStrategy
from pyflink.common.typeinfo import Types
import json
import redis
import requests
import time

class CommentProcessor(MapFunction):
    def open(self, runtime_context):
        self.redis_client = redis.Redis(host='redis', port=6379, decode_responses=True)
        self.FASTAPI_PREDICT_URL = "http://backend:8000/predict_batch"
        self.FASTAPI_RETRAIN_URL = "http://backend:8000/retrain"
        self.FASTAPI_ACTIVE_CLIENTS_URL = "http://backend:8000/active_clients"
        self.batch_texts = []
        self.batch_labels = []
        self.BATCH_SIZE = 320
        self.last_cleanup = time.time()
        self.CLEANUP_INTERVAL = 60  # Check for inactive clients every 60 seconds

    def is_client_active(self, client_id):
        """Check if client is currently active (connected via WebSocket)"""
        try:
            response = requests.get(self.FASTAPI_ACTIVE_CLIENTS_URL, timeout=5)
            if response.status_code == 200:
                data = response.json()
                connected_clients = data.get("connected_clients", [])
                return client_id in connected_clients
        except Exception as e:
            print(f"Error checking client status: {e}")
            # Fallback: check Redis directly
            return self.redis_client.sismember("active_clients", client_id)
        return False

    def cleanup_inactive_clients(self):
        """Remove keywords for clients that are no longer connected"""
        try:
            current_time = time.time()
            if current_time - self.last_cleanup < self.CLEANUP_INTERVAL:
                return
            
            self.last_cleanup = current_time
            
            # Get all client keyword keys
            client_keys = self.redis_client.keys("keywords:*")
            
            for key in client_keys:
                client_id = key.split(":")[1]
                
                # Check if client is still active
                if not self.is_client_active(client_id):
                    print(f"🧹 Cleaning up inactive client: {client_id}")
                    
                    # Remove client's keywords
                    self.redis_client.delete(key)
                    
                    # Remove from active clients set
                    self.redis_client.srem("active_clients", client_id)
                    
                    # Optionally: Clean up historical data older than X days
                    # This prevents Redis from growing indefinitely
                    self.cleanup_old_sentiment_data(client_id)
                    
        except Exception as e:
            print(f"Error during cleanup: {e}")

    def cleanup_old_sentiment_data(self, client_id, days_to_keep=7):
        """Clean up old sentiment data for disconnected clients"""
        try:
            # Get all sentiment keys for this client
            sentiment_keys = self.redis_client.keys(f"sentiment:{client_id}:*")
            
            cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
            
            for key in sentiment_keys:
                if ":history" in key:
                    # Get all history entries
                    history_data = self.redis_client.lrange(key, 0, -1)
                    
                    # Filter out old entries
                    filtered_data = []
                    for entry in history_data:
                        try:
                            data = json.loads(entry)
                            if data.get("timestamp", 0) > cutoff_time:
                                filtered_data.append(entry)
                        except:
                            continue
                    
                    # Replace with filtered data
                    if filtered_data:
                        self.redis_client.delete(key)
                        self.redis_client.rpush(key, *filtered_data)
                    else:
                        self.redis_client.delete(key)
                        
            print(f"🗑️ Cleaned up old data for client: {client_id}")
            
        except Exception as e:
            print(f"Error cleaning up old data: {e}")

    def map(self, comment_json):
        try:
            # Periodic cleanup of inactive clients
            self.cleanup_inactive_clients()
            
            comment = json.loads(comment_json)
            text = comment.get("body", "").lower()

            # Find all client-specific keyword sets
            client_keys = self.redis_client.keys("keywords:*")
            
            processed_clients = 0
            skipped_clients = 0

            for key in client_keys:
                client_id = key.split(":")[1]
                
                # Check if client is still active before processing
                if not self.is_client_active(client_id):
                    skipped_clients += 1
                    print(f"⏭️ Skipping processing for inactive client: {client_id}")
                    continue
                
                keywords = self.redis_client.smembers(key)
                matched_keywords = [kw for kw in keywords if kw in text]

                if matched_keywords:
                    try:
                        response = requests.post(self.FASTAPI_PREDICT_URL, 
                                               json={
                                                   "text": text,
                                                   "keywords": matched_keywords,
                                                   "client_id": client_id
                                               },
                                               timeout=10)
                        
                        if response.status_code == 200:
                            result = response.json()
                            if result.get("status") == "client_disconnected":
                                print(f"🔌 Client {client_id} disconnected, cleaning up...")
                                self.redis_client.delete(key)
                                self.redis_client.srem("active_clients", client_id)
                            else:
                                processed_clients += 1
                        
                    except requests.exceptions.Timeout:
                        print(f"⏰ Timeout processing for client {client_id}")
                    except Exception as e:
                        print(f"❌ Error processing for client {client_id}: {e}")

            # Log processing statistics
            if processed_clients > 0 or skipped_clients > 0:
                print(f"📊 Processed: {processed_clients} clients, Skipped: {skipped_clients} inactive clients")

            # collect for retraining
            self.batch_texts.append(text)
            
            if len(self.batch_texts) >= self.BATCH_SIZE:
                try:
                    requests.post(self.FASTAPI_RETRAIN_URL, 
                                json={
                                    "X": self.batch_texts,
                                    "y": self.batch_labels
                                },
                                timeout=30)
                    print(f"🔄 Sent batch of {len(self.batch_texts)} texts for retraining")
                except Exception as e:
                    print(f"❌ Error during retraining: {e}")
                finally:
                    self.batch_texts.clear()
                    self.batch_labels.clear()

        except Exception as e:
            print("❌ Error processing comment:", e)

        return ""

def main():
    env = StreamExecutionEnvironment.get_execution_environment()
    
    # Set parallelism to 1 for simpler connection management
    env.set_parallelism(1)


    source = KafkaSource.builder() \
        .set_bootstrap_servers("kafka:9092") \
        .set_topics("reddit_comments") \
        .set_group_id("flink-consumer") \
        .set_starting_offsets(KafkaOffsetsInitializer.earliest()) \
        .set_value_only_deserializer(SimpleStringSchema()) \
        .build()

    ds = env.from_source(source, WatermarkStrategy.no_watermarks(), "Kafka Source")
    ds = ds.map(CommentProcessor(), output_type=Types.STRING())

    env.execute("Keyword Sentiment Processor")

if __name__ == "__main__":
    main()