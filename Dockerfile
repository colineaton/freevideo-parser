FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY app.py .

# Expose port (Railway sets PORT env var)
EXPOSE 8080

# Run with python directly
CMD ["python", "app.py"]
