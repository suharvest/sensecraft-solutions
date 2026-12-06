FROM python:3.11-slim

WORKDIR /app
COPY app/ /app/

EXPOSE 8088
CMD ["python3", "/app/server.py", "--host", "0.0.0.0", "--port", "8088"]
