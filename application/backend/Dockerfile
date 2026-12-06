FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./requirements.txt
COPY application/backend/requirements.txt ./application/backend/requirements.txt
RUN pip install --no-cache-dir -r application/backend/requirements.txt
COPY commun ./commun
COPY application/backend ./application/backend
EXPOSE 8000
CMD ["uvicorn", "application.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
