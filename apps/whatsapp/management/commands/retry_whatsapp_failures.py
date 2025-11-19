import csv
from pathlib import Path
from django.core.management.base import BaseCommand
from whatsapp.tasks import send_one

class Command(BaseCommand):
    help = "Requeue WhatsApp sends from runtime/whatsapp_failures.csv"

    def add_arguments(self, parser):
        parser.add_argument("--path", default="runtime/whatsapp_failures.csv")
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        p = Path(opts["path"])
        if not p.exists():
            self.stdout.write(self.style.WARNING(f"Not found: {p}")); return

        n = 0
        with p.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                to, body = (row.get("to") or "").strip(), (row.get("body") or "").strip()
                if not (to and body):
                    continue
                if opts["limit"] and n >= opts["limit"]:
                    break
                n += 1
                if not opts["dry-run"]:
                    send_one.apply_async(kwargs={"to": to, "body": body})
        self.stdout.write(self.style.SUCCESS(f"Requeued {n} rows"))
