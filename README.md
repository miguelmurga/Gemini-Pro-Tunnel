# 🚀 APITHON - Gemini Pro API Tunnel (Gateway OpenAI-Compatible)

Este proyecto es un **API Gateway de ingeniería inversa** diseñado para transformar tu cuenta de **Gemini Pro** (la interfaz web oficial de Google) en un endpoint local compatible con el formato de OpenAI. 

A diferencia de otros scripts de scraping, APITHON utiliza una técnica de **Inyección Nativa de JS** que garantiza el bypass total de los errores **401 Unauthorized** y **400 Bad Request** impuestos por Google Cloud Armor.

## 🛠️ Cómo Funciona (Deep Sniffing & Injection)

El motor de APITHON opera en tres fases críticas:

1.  **Sincronización (Deep Sniffing)**: Playwright abre una instancia persistente de Chrome. Al enviar un mensaje manual ("hola"), el sniffer captura el token anti-CSRF (`at_token` / `SNlM0e`), el identificador de sesión (`f.sid`), el build ID (`bl`) y el token de contexto interno de Pro (`internal_context`).
2.  **Inyección Nativa (Cero 401)**: Para evitar que Google detecte peticiones externas (TLS Fingerprinting), el script inyecta un comando `fetch()` asíncrono **dentro de la propia consola del navegador**. Esto hace que la petición sea 100% legítima para Google, ya que proviene de un proceso de Chrome autenticado.
3.  **Extractor Heurístico**: Las respuestas de Gemini Pro vienen saturadas de metadatos (ubicación de Google Maps, IDs de conversación `c_` e IDs de respuesta `r_`). APITHON implementa un motor de filtrado por densidad de puntuación y longitud para extraer solo el cuerpo del mensaje humano.

## 📋 Requisitos

*   **Python 3.10+**
*   **Playwright** (`pip install playwright` y `playwright install chromium`)
*   **Flask** para el gateway.
*   **WSL con WSLg** o entorno con Servidor X (X11) para ver la ventana de Chrome y loguearte.

## 🚀 Guía de Uso Rápido

1.  **Instalar dependencias**:
    ```bash
    pip install flask playwright curl_cffi
    playwright install chromium
    ```

2.  **Iniciar el Túnel**:
    ```bash
    python3 apithon.py
    ```

3.  **Autenticación**:
    *   Se abrirá una ventana de Chrome. Inicia sesión en tu cuenta de Gemini (asegúrate de que sea la cuenta **Pro**).
    *   Escribe "hola" en el chat y envíalo.
    *   La terminal confirmará: `[!!!] PROTOCOLO GEMINI PRO ARMADO Y LISTO [!!!]`.

4.  **Consumir la API**:
    Mantén el script y el navegador abiertos. Ahora puedes usar tu Gemini Pro desde cualquier aplicación usando el formato OpenAI:

    ```bash
    curl http://localhost:5000/v1/chat/completions \
      -H 'Content-Type: application/json' \
      -H 'Authorization: Bearer UnHackerEnCapital' \
      -d '{
        "messages": [
          {"role": "user", "content": "¿Qué puedes hacer como Gemini Pro?"}
        ]
      }'
    ```

## 🛡️ Seguridad y Sesión

*   **API KEY Local**: Protegida con el Bearer Token `UnHackerEnCapital` (configurable en el script).
*   **Persistencia**: Si la sesión caduca (Error 401), simplemente envía un mensaje manual en el navegador abierto para refrescar los tokens de Google automáticamente.

---
**Desarrollado para fines de investigación y automatización personal.**
