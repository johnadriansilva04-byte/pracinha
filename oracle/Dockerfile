FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY vm.py .

# -u: log sem buffer, para acompanhar com docker compose logs -f
CMD ["python", "-u", "vm.py"]
