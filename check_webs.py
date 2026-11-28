import smtplib
import urllib.request
import urllib.error
from email.mime.text import MIMEText
from datetime import datetime
from zoneinfo import ZoneInfo
import ssl
import os

# CONFIG
urls = [
    "http://www.elrin.com",
    "https://www.miweb2.com",
    "https://www.miweb3.com",
]

EMAIL = os.environ["ALERT_EMAIL"]
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASS = os.environ["SMTP_PASS"]

# CHECK
caidas = []

for url in urls:
    try:
        req = urllib.request.Request(url, method="GET", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status != 200:
                caidas.append(f"{url} -> HTTP {resp.status}")
    except urllib.error.HTTPError as e:
        caidas.append(f"{url} -> HTTP {e.code}")
    except Exception as e:
        caidas.append(f"{url} -> {e}")

# NOTIFY
if caidas:
    msg = MIMEText("\n".join(caidas))
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL
    msg["Subject"] = f"ALERTA: Web caida {datetime.now(ZoneInfo('Europe/Madrid')).strftime('%Y-%m-%d %H:%M')}"

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_USER, EMAIL, msg.as_string())
    print(f"Enviado aviso: {len(caidas)} web(s) caida(s)")
else:
    print("Todo OK. No se envia correo.")   
