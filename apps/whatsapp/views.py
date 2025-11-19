import csv
from pathlib import Path
from django.shortcuts import render, redirect
from django.views import View
from django.contrib import messages
from django.conf import settings
from django.urls import reverse

from .tasks import send_bulk

UPLOAD_DIR = settings.MEDIA_ROOT
Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

class HomePageView(View):
    template_name = "whatsapp/home.html"

    def get(self, request):
        context = {
            "cta_url": reverse("whatsapp:upload"),
            "features": [
                {
                    "title": "Human-paced delivery",
                    "description": "Each message is spaced out and rate-limited so your UltraMsg account stays compliant.",
                },
                {
                    "title": "CSV-based targeting",
                    "description": "Drop in a spreadsheet with phone numbers and optional names—we handle parsing and queuing.",
                },
                {
                    "title": "Operational visibility",
                    "description": "Failures are logged to CSV and viewable in Flower so you always know what needs attention.",
                },
            ],
            "metrics": [
                ("60 msg/min", "default throttle"),
                ("5 min", "health heartbeat"),
                ("2-6 s", "random delay per send"),
            ],
        }
        return render(request, self.template_name, context)

class UploadAndSendView(View):
    template_name = "whatsapp/upload.html"

    def get(self, request):
        return render(request, self.template_name, {
            "default_name": settings.WHATSAPP_DEFAULT_NAME,
        })

    def post(self, request):
        csv_file = request.FILES.get("csv")
        template = request.POST.get("template", "").strip()

        if not csv_file or not template:
            messages.error(request, "Please provide a CSV file and a message template.")
            return redirect("whatsapp:upload")

        # Save upload
        target = Path(UPLOAD_DIR) / csv_file.name
        with target.open("wb+") as dst:
            for chunk in csv_file.chunks():
                dst.write(chunk)

        # Parse rows
        rows = []
        with target.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                num = (row.get("phoneNumber_fixed") or "").strip()
                if not num:
                    continue
                name = (row.get("displayName") or "").strip()
                rows.append({
                    "phoneNumber_fixed": num,
                    "displayName": name,
                })

        if not rows:
            messages.error(request, "No valid rows found (need 'phoneNumber_fixed' column).")
            return redirect("whatsapp:upload")

        send_bulk.delay(rows, template)
        messages.success(request, f"Enqueued {len(rows)} messages. Check Flower for progress.")
        return redirect("whatsapp:upload")
