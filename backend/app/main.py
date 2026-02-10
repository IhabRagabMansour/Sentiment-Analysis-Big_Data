from fastapi import FastAPI, WebSocket
import asyncio
from pydantic import BaseModel
from typing import List, Dict
from app.model import *
from fastapi.middleware.cors import CORSMiddleware
import redis
import json
from datetime import datetime
import random

r = redis.Redis(host="redis", port=6379, decode_responses=True)

app = FastAPI()
model = SentimentModel(pipeline_path="model_pipeline.pkl")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store WebSocket connections with client_id mapping
client_sockets: Dict[str, WebSocket] = {}

class PredictRequest(BaseModel):
    text: str
    client_id: str
    keywords: List[str]

class SentimentUpdate(BaseModel):
    keyword: str
    label: str

class KeywordSetRequest(BaseModel):
    client_id: str
    keywords: List[str]

class RetrainRequest(BaseModel):
    X: List[str]
    y: List[str]

class TestSentimentUpdate(BaseModel):
    client_id: str
    keyword: str
    positive: int
    negative: int

def is_client_connected(client_id: str) -> bool:
    """Check if a client is currently connected via WebSocket"""
    return client_id in client_sockets

def cleanup_disconnected_client(client_id: str):
    """Clean up keywords and data for disconnected client"""
    # Remove client's keywords from Redis
    client_key = f"keywords:{client_id}"
    r.delete(client_key)
    
    # Mark client as inactive
    r.srem("active_clients", client_id)
    
    print(f"Cleaned up data for disconnected client: {client_id}")

@app.post("/predict_batch")
async def predict_batch(req: PredictRequest):
    # Check if client is still connected before processing
    if not is_client_connected(req.client_id):
        print(f"Skipping prediction for disconnected client: {req.client_id}")
        return {"prediction": 0, "status": "client_disconnected"}
    
    result = model.predict_batch([req.text])[0]  # predict expects list
    now_ts = int(datetime.utcnow().timestamp())
    sentiment = "positive" if result == 1 else "negative"

    for keyword in req.keywords:
        # Include client_id in Redis key
        key = f"sentiment:{req.client_id}:{keyword}"
        current = r.hgetall(key)
        current.setdefault("positive", "0")
        current.setdefault("negative", "0")
        current[sentiment] = str(int(current[sentiment]) + 1)
        r.hset(key, mapping=current)

        # Include client_id in trend history key
        trend_key = f"sentiment:{req.client_id}:{keyword}:history"
        r.rpush(trend_key, json.dumps({
            "timestamp": now_ts,
            "positive": int(current["positive"]),
            "negative": int(current["negative"])
        }))
        r.ltrim(trend_key, -100, -1)

        # Send updates only to the specific client
        if req.client_id in client_sockets:
            try:
                await client_sockets[req.client_id].send_json({
                    "keyword": keyword,
                    "stats": {k: int(v) for k, v in current.items()}
                })
            except:
                # Remove dead connection and cleanup
                if req.client_id in client_sockets:
                    del client_sockets[req.client_id]
                    cleanup_disconnected_client(req.client_id)

    return {"prediction": int(result)}

@app.get("/sentiment_trend")
def get_sentiment_trend(keyword: str, client_id: str):
    key = f"sentiment:{client_id}:{keyword.lower()}:history"
    data = r.lrange(key, 0, -1)
    return [json.loads(entry) for entry in data]

@app.post("/retrain")
def retrain_model(req: RetrainRequest):
    """
    Auto-labels each incoming text with VADER, then incrementally retrains the pipeline.
    Returns the number of examples processed and a timestamp.
    """
    texts = req.X
    # retrain will pseudo-label internally and update the pipeline
    model.retrain(texts, verbose=True)

    return {
        "status":    "success",
        "processed": len(texts),
        "timestamp": int(datetime.utcnow().timestamp())
    }
    
@app.get("/sentiment_stats")
def get_sentiment_stats(keywords: str, client_id: str):
    result = {}
    for kw in keywords.lower().split(","):
        stats = r.hgetall(f"sentiment:{client_id}:{kw}") or {"positive": "0", "negative": "0"}
        pos = int(stats.get("positive", 0))
        neg = int(stats.get("negative", 0))
        total = pos + neg
        result[kw] = {
            "positive": pos,
            "negative": neg,
            "rate": f"{(pos / total * 100):.1f}%" if total > 0 else "N/A"
        }
    return result

@app.post("/set_keywords")
def set_keywords_api(data: KeywordSetRequest):
    client_key = f"keywords:{data.client_id}"
    r.delete(client_key)
    r.sadd(client_key, *[kw.lower() for kw in data.keywords])
    
    # Mark client as active
    r.sadd("active_clients", data.client_id)
    
    return {"status": "ok"}

@app.post("/set_sentiment_counts")
async def set_sentiment_counts(data: TestSentimentUpdate):
    keyword = data.keyword.lower()
    key = f"sentiment:{data.client_id}:{keyword}"
    r.hset(key, mapping={"positive": data.positive, "negative": data.negative})

    # Include client_id in trend history key
    trend_key = f"sentiment:{data.client_id}:{keyword}:history"
    now_ts = int(datetime.utcnow().timestamp())
    r.rpush(trend_key, json.dumps({
        "timestamp": now_ts,
        "positive": data.positive,
        "negative": data.negative
    }))
    r.ltrim(trend_key, -100, -1)

    # Send updates only to the specific client
    if data.client_id in client_sockets:
        try:
            await client_sockets[data.client_id].send_json({
                "keyword": keyword,
                "stats": {
                    "positive": data.positive,
                    "negative": data.negative
                }
            })
        except:
            # Remove dead connection and cleanup
            if data.client_id in client_sockets:
                del client_sockets[data.client_id]
                cleanup_disconnected_client(data.client_id)
    
    return {"status": "updated"}

@app.get("/active_keywords")
def get_keywords_api():
    return list(r.smembers("active_keywords"))

@app.get("/active_clients")
def get_active_clients():
    """Get list of currently connected clients"""
    return {
        "connected_clients": list(client_sockets.keys()),
        "active_clients_in_redis": list(r.smembers("active_clients"))
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_id = None
    
    # Wait for client to send their client_id
    try:
        message = await websocket.receive_text()
        data = json.loads(message)
        client_id = data.get("client_id")
        
        if client_id:
            # Store the connection with client_id mapping
            client_sockets[client_id] = websocket
            
            # Mark client as active in Redis
            r.sadd("active_clients", client_id)
            
            print(f"Client {client_id} connected")
            
            # Send confirmation
            await websocket.send_json({"status": "connected", "client_id": client_id})
            
            # Keep connection alive
            while True:
                await websocket.receive_text()
        else:
            await websocket.close(code=1008, reason="Client ID required")
            
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        # Clean up when connection closes
        if client_id:
            print(f"Client {client_id} disconnected")
            if client_id in client_sockets:
                del client_sockets[client_id]
            cleanup_disconnected_client(client_id)