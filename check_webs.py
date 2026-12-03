import smtplib
import urllib.request
import urllib.error
from email.mime.text import MIMEText
from datetime import datetime
from zoneinfo import ZoneInfo
import ssl
import os
import time
import socket

# ==========================================
# CONFIGURACIÓN DE WEBS A VIGILAR
# ==========================================
webs = [
   
    {"url": "https://" + "checkwebs" + "." + "infinityfreeapp.com", "keyword": None},
    {"url": "http://" + "www" + "." + "elrin.com", "keyword": "elRin"},
    {"url": "http://" + "refrescosdediez" + "." + "atwebpages.com", "keyword": "APLICACIONES"},
    {"url": "https://" + "www" + "." + "miweb2.com", "keyword": None},
    {"url": "https://" + "www" + "." + "miweb3.com", "keyword": None},
]



EMAIL = os.environ["ALERT_EMAIL"]
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASS = os.environ["SMTP_PASS"]

def comprobar_web(item):
    url = item["url"]
    keyword = item.get("keyword")
    inicio = time.perf_counter()
    fecha_check = datetime.now(ZoneInfo("Europe/Madrid")).isoformat()
    
    resultado = {
        "url": url,
        "fecha": fecha_check,
        "online": False,
        "codigo_http": 0,
        "tiempo_respuesta_ms": 0,
        "error": None
    }

    try:
        req = urllib.request.Request(url, method="GET", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            tiempo_ms = round((time.perf_counter() - inicio) * 1000)
            resultado["codigo_http"] = resp.status
            resultado["tiempo_respuesta_ms"] = tiempo_ms
            
            if resp.status != 200:
                resultado["error"] = f"HTTP {resp.status}"
                return resultado

            if keyword:
                html = resp.read().decode("utf-8", errors="ignore")
                if keyword not in html:
                    resultado["codigo_http"] = 200
                    resultado["error"] = f"Falta palabra clave: '{keyword}'"
                    return resultado

            resultado["online"] = True
            return resultado

    except urllib.error.HTTPError as e:
        resultado["tiempo_respuesta_ms"] = round((time.perf_counter() - inicio) * 1000)
        resultado["codigo_http"] = e.code
        resultado["error"] = f"HTTP {e.code} ({e.reason})"
        return resultado

    except urllib.error.URLError as e:
        resultado["tiempo_respuesta_ms"] = round((time.perf_counter() - inicio) * 1000)
        if isinstance(e.reason, socket.timeout):
            resultado["codigo_http"] = 408
            resultado["error"] = "Timeout (tardó más de 10s)"
        elif isinstance(e.reason, ssl.SSLError):
            resultado["codigo_http"] = 495
            resultado["error"] = f"Error Certificado SSL: {e.reason}"
        else:
            resultado["codigo_http"] = 0
            resultado["error"] = f"Error de conexión/DNS: {e.reason}"
        return resultado

    except Exception as e:
        resultado["tiempo_respuesta_ms"] = round((time.perf_counter() - inicio) * 1000)
        resultado["codigo_http"] = 0
        resultado["error"] = f"Error inesperado: {str(e)}"
        return resultado

# ==========================================
# PASO 1: PRIMERA COMPROBACIÓN (SIN ENVIAR CORREO)
# ==========================================
print("--- INICIANDO INTENTO 1 ---")
resultados_finales = []
pendientes_reintento = []

for item in webs:
    res = comprobar_web(item)
    if res["online"]:
        print(f"[OK] {res['url']} ({res['tiempo_respuesta_ms']} ms)")
        resultados_finales.append(res)
    else:
        print(f"[FALLO INICIAL] {res['url']} -> {res['error']}")
        pendientes_reintento.append(item)

# ==========================================
# PASO 2: ESPERA DE 2 MINUTOS Y RECOMPROBACIÓN
# ==========================================
if pendientes_reintento:
    print(f"\n--- ESPERANDO 120 SEGUNDOS PARA CONFIRMAR {len(pendientes_reintento)} WEB(S) ---")
    time.sleep(120)
    
    print("\n--- INICIANDO INTENTO 2 (CONFIRMACIÓN) ---")
    for item in pendientes_reintento:
        res = comprobar_web(item)
        estado = "RECUPERADA" if res["online"] else f"CONFIRMADA CAÍDA ({res['error']})"
        print(f"[{estado}] {res['url']} -> Código: {res['codigo_http']} | {res['tiempo_respuesta_ms']} ms")
        resultados_finales.append(res)

# ==========================================
# PASO 3: ENVÍO ÚNICO DE ALERTA SI SIGUE CAÍDA
# ==========================================
caidas_confirmadas = [r for r in resultados_finales if not r["online"]]

if caidas_confirmadas:
    lineas_correo = [
        f"• {c['url']}\n  Código: {c['codigo_http']} | Tiempo: {c['tiempo_respuesta_ms']} ms | Motivo: {c['error']}"
        for c in caidas_confirmadas
    ]
    
    msg = MIMEText("\n\n".join(lineas_correo))
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL
    msg["Subject"] = f"ALERTA CONFIRMADA: {len(caidas_confirmadas)} web(s) caída(s) - {datetime.now(ZoneInfo('Europe/Madrid')).strftime('%Y-%m-%d %H:%M')}"

    servidor_smtp = "smtp" + "." + "gmail.com"
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(servidor_smtp, 465, context=context) as server:
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_USER, EMAIL, msg.as_string())
    print(f"\nCorreo enviado UNA vez con {len(caidas_confirmadas)} web(s) caída(s).")
else:
    print("\nTodo OK (o recuperadas en el segundo intento). No se envía correo.")
