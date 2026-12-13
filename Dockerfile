FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m app && mkdir /data && chown app:app /data
COPY bridge.py .
USER app
ENV BRIDGE_DB=/data/bridge.sqlite3
EXPOSE 8000
CMD ["uvicorn", "bridge:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
