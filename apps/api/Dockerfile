FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py auth.py distance.py checkout.py relay.py relay_worker.py admin.py payments.py ./

USER 65534:65534
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
