import asyncio
import json
import re
import urllib.parse
import threading
import time
import os
import socket
import platform
from flask import Flask, request, jsonify
from playwright.async_api import async_playwright

# --- CONFIGURACIÓN ---
MOSTRAR_NAVEGADOR = True
app = Flask(__name__)
API_KEY_GATEWAY = "UnHackerEnCapital"

SESS = {
    "authuser": "0",
    "at_token": None,
    "session_id": None,
    "build_id": None,
    "reqid_counter": 100000,
    "target_url": "https://gemini.google.com",
    "status_ready": False,
    "page": None,
    "loop": None
}

def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception: return "127.0.0.1"

# --- MOTOR PLAYWRIGHT (HILO SEPARADO) ---
def start_playwright_thread():
    loop = asyncio.new_event_loop()
    SESS["loop"] = loop
    loop.run_until_complete(run_browser())

async def run_browser():
    async with async_playwright() as p:
        user_data_dir = os.path.join(os.getcwd(), "chrome_perfil")
        if platform.system() == "Linux" and "DISPLAY" not in os.environ:
            os.environ["DISPLAY"] = ":0"

        context = await p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=not MOSTRAR_NAVEGADOR,
            args=[
                "--no-sandbox", 
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage"
            ]
        )
        page = context.pages[0] if context.pages else await context.new_page()
        SESS["page"] = page

        async def sniffer(request):
            # Capturar cualquier petición POST que parezca del motor de Gemini/Bard
            if request.method == "POST" and ("StreamGenerate" in request.url or "BardChatUi" in request.url):
                try:
                    post_data = request.post_data
                    if not post_data or "f.req=" not in post_data: return

                    params = urllib.parse.parse_qs(urllib.parse.urlparse(request.url).query)
                    body = urllib.parse.parse_qs(post_data)

                    # Capturar componentes uno a uno con logs
                    if 'f.sid' in params: 
                        SESS["session_id"] = params['f.sid'][0]
                        print(f"[*] SID Capturado: {SESS['session_id'][:10]}...")
                    
                    if 'bl' in params: 
                        SESS["build_id"] = params['bl'][0]
                    
                    if 'authuser' in params: 
                        SESS["authuser"] = params['authuser'][0]

                    if '_reqid' in params: 
                        SESS["reqid_counter"] = int(params['_reqid'][0])

                    if 'f.req' in body:
                        try:
                            req_json = json.loads(body['f.req'][0])
                            inner_json = json.loads(req_json[1])
                            # Capturar el contexto interno (el token largo que empieza con !)
                            if len(inner_json) > 3 and isinstance(inner_json[3], str) and inner_json[3].startswith("!"):
                                SESS["internal_context"] = inner_json[3]
                                print(f"[*] Contexto Interno (Pro) sincronizado.")
                            
                            if "ola" in body['f.req'][0].lower():
                                SESS["req_template"] = req_json
                                SESS["last_prompt"] = "hola"
                                print("[*] Estructura f.req sincronizada.")
                        except Exception: pass

                    if 'at' in body: 
                        SESS["at_token"] = body['at'][0]
                        print(f"[*] Token 'at' sincronizado.")

                    # Si tenemos los tres pilares, el túnel está listo
                    if SESS.get("at_token") and SESS.get("req_template") and SESS.get("session_id"):
                        if not SESS["status_ready"]:
                            print("\n[!!!] PROTOCOLO GEMINI PRO ARMADO Y LISTO [!!!]")
                        SESS["status_ready"] = True
                except Exception as e:
                    pass

        page.on("request", sniffer)
        await page.goto(SESS["target_url"])
        
        print("\n[*] NAVEGADOR ABIERTO. Inicia sesión en tu cuenta PRO y envía un 'Hola'.")
        while True: await asyncio.sleep(1)

# --- INYECCIÓN DE PETICIÓN DENTRO DEL NAVEGADOR ---
async def fetch_gemini_pro_in_browser(user_query):
    page = SESS["page"]
    SESS["reqid_counter"] += 1000
    
    at_token = SESS.get("at_token")
    if not at_token:
        return "Error: No se encontró el token 'at'. Envía un 'Hola' en el navegador."

    # Estructura Pro Universal (Nueva Conversación con Contexto)
    import random, string
    random_id = ''.join(random.choices(string.ascii_lowercase + string.digits, k=32))
    
    # [ [PROMPT, 0, ...], [LANG], [CONV_DATA], INTERNAL_CONTEXT, RANDOM_ID ]
    inner_structure = [
        [user_query, 0, None, None, None, None, 0],
        ["es-419"],
        ["", "", "", None, None, None, None, None, None, ""],
        SESS.get("internal_context", ""), # El token ! es vital para Pro
        random_id
    ]
    
    freq_payload = [None, json.dumps(inner_structure)]
    
    # Datos para la inyección
    base_url = f"https://gemini.google.com/_/BardChatUi/data/assistant.lamda.BardFrontendService/StreamGenerate"
    params = f"?authuser={SESS['authuser']}&bl={SESS['build_id']}&f.sid={SESS['session_id']}&hl=es&_reqid={SESS['reqid_counter']}&rt=c"
    
    # Inyección asíncrona usando paso de argumentos seguro
    js_code = """
    async ([url, freq, at]) => {
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                    'X-Same-Domain': '1'
                },
                body: 'f.req=' + encodeURIComponent(freq) + '&at=' + encodeURIComponent(at)
            });
            return await response.text();
        } catch (e) {
            return "JS_ERROR: " + e.message;
        }
    }
    """
    
    try:
        raw_response = await page.evaluate(js_code, [base_url + params, json.dumps(freq_payload), at_token])
        
        if "JS_ERROR" in raw_response:
            return f"Error en el navegador: {raw_response}"

        # Parsear respuesta (Extractor Brute Force de Alta Fidelidad)
        # Buscamos cualquier string entre comillas escapadas, sin importar los corchetes
        all_strings = re.findall(r'\\"(.*?)\\"', raw_response)
        if all_strings:
            candidates = []
            for s in all_strings:
                # Limpiar escapes de Google (\n, \", etc)
                s_clean = s.replace('\\\\n', '\n').replace('\\n', '\n').replace('\\"', '"').strip()
                
                # --- FILTROS DE EXCLUSIÓN AGRESIVOS ---
                if s.startswith("rc_") or s.startswith("c_") or s.startswith("r_"): continue
                if "//www.google.com/maps" in s or "SWML_DESCRIPTION" in s: continue
                if len(s_clean) < 15: continue # Descartar textos muy cortos (títulos, etiquetas)
                if " " not in s_clean: continue # Un mensaje humano siempre tiene espacios
                
                # Si el bloque contiene palabras comunes o puntuación, es un candidato fuerte
                candidates.append(s_clean)
            
            if candidates:
                # En Gemini Pro, el cuerpo principal es el bloque que sobrevive 
                # y que tiene la mayor longitud combinada con signos de puntuación.
                # Esto evita que los títulos (aunque sean largos) ganen al contenido.
                return max(candidates, key=lambda x: len(x) + (x.count('.') * 20) + (x.count(',') * 10))
        
        if "401" in raw_response: return "Error 401: Sesión expirada."
        if "400" in raw_response: return "Error 400: Petición rechazada (Estructura)."
        return "Gemini Pro respondió, pero el extractor no pudo aislar el cuerpo del mensaje."
        
        if "401" in raw_response: return "Error 401: Sesión expirada."
        if "400" in raw_response: return "Error 400: Petición rechazada."
        return "Gemini Pro respondió, pero no se pudo extraer el texto humano."
    except Exception as e:
        return f"Error de inyección: {str(e)}"




# --- API GATEWAY ---
@app.route('/v1/chat/completions', methods=['POST'])
def apithon_gateway():
    if request.headers.get("Authorization") != f"Bearer {API_KEY_GATEWAY}":
        return jsonify({"error": "Unauthorized"}), 401
    
    user_input = request.json.get("messages", [{}])[-1].get("content", "")
    
    # Ejecutar la inyección asíncrona desde el hilo de Flask
    future = asyncio.run_coroutine_threadsafe(fetch_gemini_pro_in_browser(user_input), SESS["loop"])
    output_text = future.result(timeout=60)
    
    return jsonify({"choices": [{"message": {"role": "assistant", "content": output_text}}], "model": "gemini-pro-injection"})

if __name__ == "__main__":
    threading.Thread(target=start_playwright_thread, daemon=True).start()
    
    print("[*] Esperando sincronización con el navegador...")
    while not SESS["status_ready"]: time.sleep(1)
    
    host_ip = get_lan_ip()
    print(f"\n[+] GATEWAY PRO ACTIVO: http://{host_ip}:5000/v1/chat/completions")
    print(f"[*] USANDO INYECCIÓN NATIVA (Cero 401)")
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
