# BD25_Project_M5_A

# Sentiment Analysis Pipeline — TUHH Big Data Lab Project

This project implements a **real-time sentiment analysis system** based on Reddit comments. It includes a full data streaming pipeline using **Apache Kafka**, **Apache Flink**, and **FastAPI**, along with a **React-based frontend** and full cloud deployment using **Docker** and **DigitalOcean**.

---

## Project Overview

This system allows users to track and compare the sentiment of two keywords across Reddit comments in real time. The architecture includes:

* **Data Producer**: Streams Reddit comments into Kafka
* **Kafka**: Central streaming hub
* **Flink Consumer**: Real-time sentiment classification using ML model
* **Backend (FastAPI)**: API and WebSocket server for predictions, tracking, and client state
* **Frontend (React + Vite)**: User-friendly dashboard to view sentiment trends
* **Redis**: Caching layer for fast data access
* **Nginx**: Reverse proxy for routing frontend and backend in production
* **Cloud Deployment**: Using DockerHub, Compose, and DigitalOcean

---

## 🛠️ Setup Instructions

### Prerequisites

* Docker & Docker Compose
* Internet access (for pulling images)
* Optional: `.env` file (for secrets/configs)

---

## 📦 Deployment

To run the project locally or on a cloud droplet:

1. Clone this repository and navigate into it:

   ```bash
   git clone git@collaborating.tuhh.de:e-19/teaching/bd25_project_m5_a.git
   cd bd25_project_m5_a
   ```

2. Run the deployment script:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```
   * Script only for the main branch **Main Branch: PyFlink**
   
   **Second Implementation Branch: Flink**
   ```bash
    docker compose up -d
   ```

3. Open the application:

   * Visit [164.90.183.193](http://164.90.183.193) in your browser for PyFlink Implementation
   * Visit [http://35.195.244.230:5000/](http://35.195.244.230:5000/) in your browser for Flink Implementation
---

## 🧱 Architecture

```
                        +--------------+
                        |   Frontend   |
                        |  (React.js)  |
                        +------+-------+
                               |
                               ↓
                        +------+-------+
                        |    Nginx     |  ← Reverse Proxy
                        +------+-------+
                               |
         +---------------------+-------------------+
         |                                         |
 +-------v--------+                      +---------v--------+
 |   FastAPI API  |                      |     WebSocket     |
 |    (Backend)   |                      |    Connection     |
 +-------+--------+                      +---------+---------+
         |                                          |
         ↓                                          ↓
 +------------------+                   +----------------------+
 |   Redis Store    |                   |    Active Clients    |
 +------------------+                   +----------------------+

    ↑      Kafka Topics: reddit_comments
    |         
+---+---+        +-------------+         +-----------+
|Producer| ---> | Apache Kafka | <--->  | Flink Job |
+--------+      +-------------+         +-----------+
```

---

## 🌐 URLs

* **Frontend UI**: `http://<server-ip>`
* **Backend API**: `http://<server-ip>:8000`
* **Flink Dashboard**: `http://<server-ip>:8081`

---

## 🧪 Testing

1. Use the UI to enter two keywords.
2. Sentiment stats and charts update in real-time.
3. Use WebSockets for instant updates.
4. Flink continuously processes streamed comments and retrains the model in batches.
5. Multiple users can use the application

---

## ☁️ Cloud Deployment (DigitalOcean)

Deployment steps:

1. Build and push Docker images:

   ```bash
    docker build -t <dockerhub-username>/sentiment-backend ./backend
    docker build -t <dockerhub-username>/sentiment-frontend ./frontend
    docker build -t <dockerhub-username>/sentiment-producer ./producer
    docker build -t <dockerhub-username>/sentiment-consumer ./consumer

    docker push <dockerhub-username>/sentiment-backend
    docker push <dockerhub-username>/sentiment-frontend
    docker push <dockerhub-username>/sentiment-producer
    docker push <dockerhub-username>/sentiment-consumer
   ```
2. Launch a **DigitalOcean Droplet** (Ubuntu + Docker preinstalled).

3. Transfer your project files and `docker-compose.yml`.

4. Run:

   ```bash
   docker-compose up -d
   ```

5. Set up a domain and point it to your droplet IP.

6. Configure Nginx to serve via your domain.

---

## 📁 Docker Images (on DockerHub)

### PyFlink Implementation
* [`sentiment-frontend`](https://hub.docker.com/r/ihabmansour/sentiment-frontend)
* [`sentiment-backend`](https://hub.docker.com/r/ihabmansour/sentiment-backend)
* [`sentiment-producer`](https://hub.docker.com/r/ihabmansour/sentiment-producer)
* [`sentiment-consumer`](https://hub.docker.com/r/ihabmansour/sentiment-consumer)

### Flink Implementation
* [`sentiment-frontend`](https://hub.docker.com/r/simed399/bigdata6-backend)
* [`sentiment-backend`](https://hub.docker.com/r/simed399/bigdata6-flink-jobmanager)
* [`sentiment-producer`](https://hub.docker.com/r/simed399/bigdata6-frontend)
* [`sentiment-consumer`](https://hub.docker.com/r/simed399/bigdata6-flink-taskmanager)
---

## 📜 Technologies Used

| Layer      | Technology                    |
| ---------- | ----------------------------- |
| Frontend   | React, Tailwind, Vite         |
| Backend    | FastAPI, WebSocket            |
| ML         | TensorFlow, vaderSentiment    |
| Stream     | Apache Kafka, Apache Flink    |
| Data Store | Redis                         |
| Deployment | Docker, Docker Compose, Nginx |
| Hosting    | DigitalOcean                  |

---

## 📊 Project Features

* Real-time sentiment analysis
* Keyword-based filtering
* WebSocket-powered live updates
* Historical trend tracking
* Automatic cleanup of inactive sessions
* Scalable, containerized microservices architecture

---

## 🎓 Acknowledgement

This project was developed as part of the **Big Data Lab Module at TUHH**. The sentiment model is trained from scratch using streaming Reddit data from [Pushshift.io](https://zenodo.org/records/3608135).
