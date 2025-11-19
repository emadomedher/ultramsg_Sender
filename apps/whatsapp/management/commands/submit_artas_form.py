from django.core.management.base import BaseCommand, CommandError
from contactbot.tasks import submit_artas_form_task
from faker import Faker
import random
from wordfreq import top_n_list

# Load top 10,000 most common Arabic words
ARABIC_WORDS = top_n_list("ar", 10000)
# Initialize Faker with Arabic (Saudi Arabia) locale
fake = Faker("ar_SA")

PROJECTS=["artas14","artas12","notSure"]
PURPOSE=["buy","visit","general"]

def random_arabic_name():
    """
    Generate a random Arabic name of 4 parts:
    firstname name name lastname
    """
    parts = [
        fake.first_name(),
        fake.first_name(),
        fake.first_name(),
        fake.last_name()
    ]
    return " ".join(parts)

def random_project():
    return random.choice(PROJECTS)

def random_purpose():
    return random.choice(PURPOSE)

def random_saudi_mobile():
    """
    Generate a random Saudi mobile number in the format 05xxxxxxxx
    """
    # Generate 8 random digits after "05"
    digits = ''.join(str(random.randint(0, 9)) for _ in range(8))
    return "05" + digits

def random_email():
    """
    Generate a random email with randomized domain.
    """
    username = fake.user_name()
    domains = [
        "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
        "protonmail.com", "icloud.com", "mail.com", "aol.com",
        "zoho.com", "gmx.com"
    ]
    domain = random.choice(domains)
    return f"{username}@{domain}"

def random_arabic_text(length: int) -> str:
    """
    Generate random Arabic text of approximately the given length,
    using real Arabic words from wordfreq.
    """
    words = []
    current_length = 0
    while current_length < length:
        word = random.choice(ARABIC_WORDS)
        if current_length + len(word) + 1 > length:
            break
        words.append(word)
        current_length += len(word) + 1
    return " ".join(words)

class Command(BaseCommand):
    help = "Submit the Artas contact form via Celery."

    def add_arguments(self, parser):
        return

    def handle(self, *args, **opts):
        for i in range(2):
            payload = dict(
                name=random_arabic_name(),
                phone=random_saudi_mobile(),
                email=random_email(),
                message=random_arabic_text(1000),
                purpose_text=opts["purpose"],
                project_text=opts["project"],
            )
            # if opts["sync"]:
            #     # Direct call (no Celery), useful for quick testing
            #     from whatsapp.tasks import _run_playwright
            #     import asyncio
            #     result = asyncio.run(_run_playwright(**payload))
            #     self.stdout.write(self.style.SUCCESS(f"[SYNC] {result}"))
            #     return

            # Enqueue to Celery
            async_result = submit_artas_form_task.apply_async(kwargs=payload, countdown=0)
            self.stdout.write(self.style.SUCCESS(f"Enqueued task id={async_result.id}"))
