"""Send ERPIntel Turkish outreach emails via Gmail SMTP (smtp.gmail.com:587).

Usage:
  set GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
  python scripts/send_outreach_email.py --category cat1 --to cuneyttyler@gmail.com --company "Örnek Metal A.Ş."
"""

import argparse
import getpass
import os
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
EMAIL_DIR = BASE_DIR / "docs" / "outreach_emails"
LOGO_PATH = EMAIL_DIR / "erpintel-logo.png"

TEMPLATES = {
    "cat1": {
        "file": EMAIL_DIR / "email_cat1_kobi_atolye.html",
        "subject": "ERPIntel | Yapay Zekâ Destekli Üretim ve Maliyet Yönetimi — Anında Başlayın",
    },
    "cat2": {
        "file": EMAIL_DIR / "email_cat2_osb_orta_olcekli.html",
        "subject": "ERPIntel | OSB Fabrikaları İçin Yapay Zekâ Doğal ERP (MRP, WMS, İK & GİB)",
    },
    "cat3": {
        "file": EMAIL_DIR / "email_cat3_kurumsal_coklu_tesis.html",
        "subject": "ERPIntel Kurumsal | Çoklu Tesis, Lot/SKT Takibi ve Özel GPU Altyapısı",
    },
}


def build_message(sender: str, recipient: str, category: str, company_name: str) -> MIMEMultipart:
    cfg = TEMPLATES[category]
    html_body = cfg["file"].read_text(encoding="utf-8").replace("{{COMPANY_NAME}}", company_name)

    msg = MIMEMultipart("related")
    msg["From"] = "ERPIntel <support@erpintel.net>"
    msg["To"] = recipient
    msg["Reply-To"] = "support@erpintel.net"
    msg["Subject"] = cfg["subject"]
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="erpintel.net")

    alt = MIMEMultipart("alternative")
    plain_fallback = (
        f"Sayın {company_name} Yetkilisi,\n\n"
        "ERPIntel (https://erpintel.net), mevcut yazılımlarınızdan (Logo, Mikro, Netsis) 1 günde veri aktarımı, "
        "kayıt olup hemen kullanmaya başlayabileceğiniz anında kurulum, yapay zekâ doğal (AI-native) mimari ve "
        "çok daha ekonomik TL paketleriyle üretim süreçlerinizi tek platformda birleştirir.\n\n"
        "Detaylı bilgi ve kayıt için: https://erpintel.net\n"
        "Destek: support@erpintel.net | 0533 632 12 54\n"
    )
    alt.attach(MIMEText(plain_fallback, "plain", "utf-8"))
    alt.attach(MIMEText(html_body, "html", "utf-8"))
    msg.attach(alt)

    if LOGO_PATH.exists():
        with open(LOGO_PATH, "rb") as f:
            img = MIMEImage(f.read(), _subtype="png")
            img.add_header("Content-ID", "<erpintel-logo>")
            img.add_header("Content-Disposition", "inline", filename="erpintel-logo.png")
            msg.attach(img)

    return msg


def main():
    parser = argparse.ArgumentParser(description="Send ERPIntel Turkish outreach email via Gmail SMTP.")
    parser.add_argument("--category", choices=["cat1", "cat2", "cat3"], default="cat1", help="Target customer tier template")
    parser.add_argument("--to", required=True, help="Recipient email address")
    parser.add_argument("--company", default="Değerli İş Ortağımız", help="Company name placeholder")
    parser.add_argument("--sender", default=os.environ.get("ERPINTEL_SMTP_USER", "support@erpintel.net"), help="Sender address")
    parser.add_argument("--dry-run", action="store_true", help="Build MIME message without connecting to SMTP")
    args = parser.parse_args()

    msg = build_message(args.sender, args.to, args.category, args.company)

    if args.dry_run:
        print(f"[DRY RUN] Built '{args.category}' email from {args.sender} to {args.to} ({len(msg.as_string())} bytes)")
        return

    for env_path in (BASE_DIR / ".env", BASE_DIR / "backend" / ".env"):
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k in ("ERPINTEL_SMTP_HOST", "ERPINTEL_SMTP_PORT", "ERPINTEL_SMTP_USER", "ERPINTEL_SMTP_PASS") and v:
                        os.environ.setdefault(k, v)

    smtp_host = os.environ.get("ERPINTEL_SMTP_HOST", "smtp.mx.cloudflare.net").strip()
    smtp_port = int(os.environ.get("ERPINTEL_SMTP_PORT", "465") or 465)
    smtp_user = os.environ.get("ERPINTEL_SMTP_USER", args.sender).strip()
    smtp_pass = os.environ.get("ERPINTEL_SMTP_PASS", "").strip()
    if not smtp_pass:
        smtp_pass = getpass.getpass(f"Enter SMTP Password for {smtp_user}: ").strip()

    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

    print(f"Test email ({args.category}) sent successfully from support@erpintel.net to {args.to}!")


if __name__ == "__main__":
    main()
