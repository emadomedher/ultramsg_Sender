# WhatsApp Bulk Sender (Dev Setup)

Django + Celery + Flower app to send WhatsApp via UltraMsg with rate limits, retries, and CSV failure logging.

## Prerequisites
- Docker & Docker Compose
- UltraMsg instance id & token
- CSV with: `phoneNumber_fixed,displayName`

## Configure
Edit `ultramsg_sender/settings.py`:
```python
ULTRA_INSTANCE_ID = "your-instance-id"
ULTRA_TOKEN = "your-ultramsg-token"
WHATSAPP_DEFAULT_NAME = "Customer"
WHATSAPP_RATE_PER_MIN = 60
```

## Run
```bash
docker compose up --build -d
# Web UI: http://localhost:8000/send/
# Flower:  http://localhost:5555
```

## Send via UI
Upload CSV and enter template, e.g.:
```
Hi {name}, quick update from our team. Reply STOP to opt out.
```

## CLI
```bash
# Enqueue from CSV
docker compose exec web python manage.py send_whatsapp_from_csv --path /app/Customer_Good_Numbers.csv --template "Hi {name}..." --limit 50

# Retry failures
docker compose exec web python manage.py retry_whatsapp_failures --limit 20
```

Notes:
- Failures logged to `runtime/whatsapp_failures.csv`.
- Each message sleeps 2–6s and tasks are rate-limited per minute.
- Start with a low rate and warm up.
