"""Send categorized ERPIntel outreach emails to companies in docs/ERPIntel_Turkey_81_Cities_Customers_Strategy.docx."""

import csv
import os
import re
import smtplib
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from send_outreach_email import build_message  # noqa: E402

DOCX_PATH = BASE_DIR / "docs" / "ERPIntel_Turkey_81_Cities_Customers_Strategy.docx"
LOG_CSV_PATH = BASE_DIR / "docs" / "outreach_campaign_results.csv"
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")


def load_smtp_env() -> tuple[str, int, str, str]:
    for env_path in (BASE_DIR / ".env", BASE_DIR / "backend" / ".env"):
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k in ("ERPINTEL_SMTP_HOST", "ERPINTEL_SMTP_PORT", "ERPINTEL_SMTP_USER", "ERPINTEL_SMTP_PASS") and v:
                        os.environ.setdefault(k, v)
    host = os.environ.get("ERPINTEL_SMTP_HOST", "smtp.mx.cloudflare.net").strip()
    port = int(os.environ.get("ERPINTEL_SMTP_PORT", "465") or 465)
    user = os.environ.get("ERPINTEL_SMTP_USER", "api_token").strip()
    pw = os.environ.get("ERPINTEL_SMTP_PASS", "").strip()
    if not pw:
        raise RuntimeError("ERPINTEL_SMTP_PASS is not set in backend/.env")
    return host, port, user, pw


def map_category(cat_text: str) -> str:
    t = (cat_text or "").lower()
    if "3" in t or "kurumsal" in t or "enterprise" in t:
        return "cat3"
    if "2" in t or "osb" in t or "professional" in t:
        return "cat2"
    return "cat1"


def parse_companies() -> list[dict[str, str]]:
    with zipfile.ZipFile(DOCX_PATH) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    companies: list[dict[str, str]] = []
    for tbl in root.findall(".//w:tbl", NS):
        rows = tbl.findall(".//w:tr", NS)
        if not rows:
            continue
        hdr = ["".join(t.text or "" for t in tc.findall(".//w:t", NS)).strip() for tc in rows[0].findall("./w:tc", NS)]
        if len(hdr) < 6 or "Company Name" not in hdr[1]:
            continue
        for tr in rows[1:]:
            cells = ["".join(t.text or "" for t in tc.findall(".//w:t", NS)).strip() for tc in tr.findall("./w:tc", NS)]
            if len(cells) < 6:
                continue
            companies.append(
                {
                    "assigned_category": cells[0],
                    "company": cells[1],
                    "location": cells[2],
                    "email": cells[5].strip(),
                    "template": map_category(cells[0]),
                }
            )
    return companies


def open_smtp(host: str, port: int, user: str, pw: str):
    if port == 465:
        srv = smtplib.SMTP_SSL(host, port, timeout=30)
        srv.ehlo()
    else:
        srv = smtplib.SMTP(host, port, timeout=30)
        srv.ehlo()
        srv.starttls()
        srv.ehlo()
    srv.login(user, pw)
    return srv


def main():
    host, port, user, pw = load_smtp_env()
    companies = parse_companies()
    print(f"Parsed {len(companies)} company rows from {DOCX_PATH.name}")

    sent_ok = 0
    failed = 0
    skipped = 0
    seen_emails: set[str] = set()

    srv = open_smtp(host, port, user, pw)
    try:
        with open(LOG_CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "company", "location", "assigned_category", "template", "email", "status", "error"])

            for idx, item in enumerate(companies, start=1):
                raw_email = item["email"]
                # Take first email if multiple separated by / or ; or ,
                first_email = re.split(r"[,;/\s]+", raw_email)[0].strip() if raw_email else ""
                if not first_email or not EMAIL_RE.match(first_email):
                    skipped += 1
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), item["company"], item["location"], item["assigned_category"], item["template"], raw_email, "SKIPPED", "No valid email"])
                    f.flush()
                    continue

                email_key = first_email.lower()
                if email_key in seen_emails:
                    skipped += 1
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), item["company"], item["location"], item["assigned_category"], item["template"], first_email, "SKIPPED", "Duplicate email"])
                    f.flush()
                    continue
                seen_emails.add(email_key)

                msg = build_message("support@erpintel.net", first_email, item["template"], item["company"])
                err_msg = ""
                ok = False
                for attempt in (1, 2):
                    try:
                        srv.send_message(msg)
                        ok = True
                        break
                    except Exception as exc:
                        err_msg = str(exc)
                        try:
                            srv.quit()
                        except Exception:
                            pass
                        time.sleep(1)
                        try:
                            srv = open_smtp(host, port, user, pw)
                        except Exception as conn_exc:
                            err_msg = f"{err_msg} | reconnect: {conn_exc}"

                if ok:
                    sent_ok += 1
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), item["company"], item["location"], item["assigned_category"], item["template"], first_email, "SENT", ""])
                else:
                    failed += 1
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), item["company"], item["location"], item["assigned_category"], item["template"], first_email, "FAILED", err_msg[:250]])
                f.flush()

                if idx % 25 == 0 or idx == len(companies):
                    print(f"Progress {idx}/{len(companies)}: sent={sent_ok}, failed={failed}, skipped={skipped}")
    finally:
        try:
            srv.quit()
        except Exception:
            pass

    print(f"CAMPAIGN DONE: total_rows={len(companies)}, sent={sent_ok}, failed={failed}, skipped={skipped}")
    print(f"Log saved to: {LOG_CSV_PATH}")


if __name__ == "__main__":
    main()
