import csv, json, random, time
from pathlib import Path
from datetime import datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter, retry_if_exception_type
from celery import shared_task, Task
from django.conf import settings

ULTRA_URL = settings.ULTRA_API_URL
TOKEN = settings.ULTRA_TOKEN
FAIL_CSV = Path(settings.WHATSAPP_FAILURE_CSV)
FAIL_CSV.parent.mkdir(parents=True, exist_ok=True)

def _append_failure(row: dict):
    header = ["timestamp", "to", "body", "error", "response"]
    exists = FAIL_CSV.exists()
    with FAIL_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        if not exists: w.writeheader()
        w.writerow({
            "timestamp": datetime.utcnow().isoformat(),
            "to": row.get("to"),
            "body": row.get("body"),
            "error": row.get("error"),
            "response": json.dumps(row.get("response"), ensure_ascii=False),
        })

class BaseTask(Task):
    rate_limit = f"{settings.WHATSAPP_RATE_PER_MIN}/m"

@retry(
    retry=retry_if_exception_type(httpx.HTTPError),
    wait=wait_exponential_jitter(initial=2, max=60),
    stop=stop_after_attempt(5),
    reraise=True,
)
def _ultra_send(to: str, body: str):
    time.sleep(random.uniform(2.0, 6.0))
    with httpx.Client(timeout=20) as client:
        r = client.post(ULTRA_URL, params={"token": TOKEN}, data={"to": to, "body": body})
        if 500 <= r.status_code < 600:
            r.raise_for_status()
        try:
            data = r.json()
        except Exception:
            data = {"text": r.text}
        if r.status_code >= 400:
            _append_failure({"to": to, "body": body, "error": f"HTTP {r.status_code}", "response": data})
            return {"ok": False, "status": r.status_code, "response": data}
        return {"ok": True, "status": r.status_code, "response": data}

@shared_task(bind=True, base=BaseTask, name="whatsapp.send_one")
def send_one(self, to: str, body: str):
    try:
        return _ultra_send(to=to, body=body)
    except httpx.HTTPError as e:
        _append_failure({"to": to, "body": body, "error": f"HTTPError: {e}", "response": {}})
        return {"ok": False, "error": str(e)}

@shared_task(name="whatsapp.send_bulk")
def send_bulk(rows: list[dict], template: str):
    for r in rows:
        to = (r.get("phoneNumber_fixed") or "").strip()
        if not to:
            continue
        name = (r.get("displayName") or "").strip()
        if not name:
            name = getattr(settings, "WHATSAPP_DEFAULT_NAME", "Customer")
        body = template.format(name=name)
        send_one.apply_async(kwargs={"to": to, "body": body})

@shared_task(name="whatsapp.health_ping")
def health_ping():
    return {"status": "ok", "ts": datetime.utcnow().isoformat()}

import asyncio
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

ARTAS_URL = "https://www.artas.sa"

@shared_task(name="artas.submit_form")
def submit_artas_form(*, name: str, phone: str, email: str, message: str,
                      purpose_text: str = "حجز زيارة", project_text: str = "أرتاس 12") -> dict:
    """
    Celery task: use Playwright headless Chromium to submit the contact form at artas.sa
    """
    return asyncio.run(_run_playwright(name, phone, email, message, purpose_text, project_text))


async def _run_playwright(name, phone, email, message, purpose_text, project_text) -> dict:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(locale="ar-SA", user_agent="Mozilla/5.0")
        page = await ctx.new_page()

        await page.goto(ARTAS_URL, wait_until="networkidle", timeout=30000)
        await page.wait_for_selector("form#contact-form", timeout=20000)

        # Fill fields (keep honeypot empty)
        await page.fill('form#contact-form input[name="name"]', name)
        await page.fill('form#contact-form input[name="phone"]', phone)
        await page.fill('form#contact-form input[name="email"]', email)
        await page.fill('form#contact-form textarea[name="message"]', message)

        # Combobox 1: purpose
        purpose_combo = page.locator('form#contact-form button[role="combobox"]').nth(0)
        await purpose_combo.click()
        try:
            await page.get_by_role("option", name=purpose_text).click(timeout=5000)
        except PlaywrightTimeout:
            await page.get_by_text(purpose_text, exact=True).click(timeout=5000)

        # Combobox 2: project
        project_combo = page.locator('form#contact-form button[role="combobox"]').nth(1)
        await project_combo.click()
        try:
            await page.get_by_role("option", name=project_text).click(timeout=5000)
        except PlaywrightTimeout:
            await page.get_by_text(project_text, exact=True).click(timeout=5000)

        # Consent checkbox
        consent_btn = page.locator('form#contact-form button#consent[role="checkbox"]')
        state = await consent_btn.get_attribute("data-state")
        if state != "checked":
            await consent_btn.click()

        # Submit
        await page.click('form#contact-form button[type="submit"]')

        # Success check
        submit_ok = False
        try:
            async with page.expect_response(lambda r: r.request.method == "POST" and r.ok, timeout=12000):
                pass
            submit_ok = True
        except PlaywrightTimeout:
            for text in ("تم الإرسال", "شكراً", "تم استلام", "نجاح"):
                els = page.get_by_text(text)
                if await els.count() and await els.first.is_visible():
                    submit_ok = True
                    break

        snap = await page.content()
        result = {
            "success": submit_ok,
            "final_url": page.url,
            "html_len": len(snap),
        }

        await browser.close()
        return result
