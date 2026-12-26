FROM python:3.12-slim
WORKDIR /srv
RUN pip install --no-cache-dir fastapi==0.168.5 uvicorn==0.58.0
COPY server.py .
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "9100"]