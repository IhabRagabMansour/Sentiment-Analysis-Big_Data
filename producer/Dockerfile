FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy producer script only
COPY producer.py .

# Default command
CMD ["python", "producer.py"]
