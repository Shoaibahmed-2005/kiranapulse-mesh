FROM python:3.12-slim

WORKDIR /app
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "from urllib.request import urlretrieve; urlretrieve('https://truststore.pki.rds.amazonaws.com/ap-south-1/ap-south-1-bundle.pem', '/app/rds-ca.pem')"
COPY apps/api/*.py ./
COPY database ./database
COPY scripts/setup-local-db.py scripts/initialize-demo.py ./scripts/

USER 65534:65534
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
