import csv
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from whatsapp.tasks import send_bulk

class Command(BaseCommand):
    help = "Queue WhatsApp sends from CSV with phoneNumber_fixed, displayName (optional)."

    def add_arguments(self, parser):
        parser.add_argument("--path", required=True, help="Path to CSV")
        parser.add_argument("--template", required=True, help="Message template; supports {name}")
        parser.add_argument("--limit", type=int, default=0, help="Limit rows (0=all)")

    def handle(self, *args, **opts):
        p = Path(opts["path"])
        if not p.exists():
            raise CommandError(f"Not found: {p}")

        rows = []
        with p.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, start=1):
                if opts["limit"] and i > opts["limit"]:
                    break
                num = (row.get("phoneNumber_fixed") or "").strip()
                if not num:
                    continue
                rows.append({
                    "phoneNumber_fixed": num,
                    "displayName": (row.get("displayName") or "").strip(),
                })

        if not rows:
            self.stdout.write(self.style.WARNING("No valid rows found."))
            return

        send_bulk.delay(rows, opts["template"])
        self.stdout.write(self.style.SUCCESS(f"Enqueued {len(rows)} messages"))
