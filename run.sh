#!/bin/bash

echo "🚀 Starting Flink Sentiment Analysis Cluster..."

# Stop any existing services
echo "🧹 Cleaning up..."
docker-compose down

# pull latest images
echo "🔄 Pulling latest Docker images..."
docker-compose pull

# Start base services
echo "🏗️ Starting base services..."
docker-compose up
