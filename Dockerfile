FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]

# Default: API. Override in docker-compose for consumer.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
