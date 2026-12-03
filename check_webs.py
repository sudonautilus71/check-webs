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
# Ahora usamos diccionarios para añadir palabra clave opcional y preparar la BD
webs = [
    {"url": "https://infinityfreeapp.com", "keyword": "CHECKWEBS"},
    {"url": "http://elrin.com", "keyword": "elRin"},
    {"url": "https://miweb2.com", "keyword": None},
    {"url": "https://miweb3.com", "keyword": None},
]

EMAIL = os.environ["ALERT_EMAIL"]
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASS = os.environ["SMTP_PASS"]

def comprobar_web(item):
    url = item["url"]
    keyword = item.get("keyword")
    inicio = time.perf_counter()
    fecha_check = datetime.now(ZoneInfo("Europe/Madrid")).isoformat()
    
    # Estructura de datos lista para insertar en tu futura Base de Datos
    resultado = {
        "url": url,
        "fecha": fecha_check,
        "online": False,
        "codigo_http": 0,          # 200, 404, 500, o 0 si no hubo respuesta HTTP
        "tiempo_respuesta_ms": 0,  # Vital para gráficas de rendimiento en informes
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

            # Mejora: Comprobar si el contenido real está en la página
            if keyword:
                html = resp.read().decode("utf-8", errors="ignore")
                if keyword not in html:
                    resultado["codigo_http"] = 200
                    resultado["error"] = f"Falta palabra clave: '{keyword}' (posible bloqueo o web rota)"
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
# 1. PRIMERA COMPROBACIÓN
# ==========================================
resultados_finales = []
pendientes_reintento = []

for item in webs:
    res = comprobar_web(item)
    if res["online"]:
        resultados_finales.append(res)
    else:
        pendientes_reintento.append(item)

# ==========================================
# 2. SEGUNDA COMPROBACIÓN (SI HAY FALLOS)
# ==========================================
if pendientes_reintento:
    print(f"Fallo detectado en {len(pendientes_reintento)} web(s). Esperando 2 minutos para confirmar...")
    time.sleep(120)
    
    for item in pendientes_reintento:
        res = comprobar_web(item)
        resultados_finales.append(res)

# ==========================================
# 3. FILTRAR CAÍDAS Y PREPARAR ENVÍO
# ==========================================
caidas_confirmadas = [r for r in resultados_finales if not r["online"]]

# AQUÍ ES DONDE EN EL FUTURO GUARDARÁS `resultados_finales` EN TU BASE DE DATOS
for r in resultados_finales:
    estado = "OK" if r["online"] else f"CAÍDA ({r['error']})"
    print(f"[{r['fecha']}] {r['url']} -> Código: {r['codigo_http']} | {r['tiempo_respuesta_ms']} ms | {estado}")

if caidas_confirmadas:
    lineas_correo = [
        f"• {c['url']}\n  Código: {c['codigo_http']} | Tiempo: {c['tiempo_respuesta_ms']} ms | Motivo: {c['error']}"
        for c in caidas_confirmadas
    ]
    
    msg = MIMEText("\n\n".join(lineas_correo))
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL
    msg["Subject"] = f"ALERTA: {len(caidas_confirmadas)} web(s) caída(s) - {datetime.now(ZoneInfo('Europe/Madrid')).strftime('%Y-%m-%d %H:%M')}"

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("://gmail.com", 465, context=context) as server:
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_USER, EMAIL, msg.as_string())
    print(f"Enviado aviso por correo de {len(caidas_confirmadas)} web(s) caída(s).")
else:
    print("Todo OK. No se envía correo.")
