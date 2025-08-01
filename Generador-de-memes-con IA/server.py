import os
from flask import Flask, request, jsonify
from flask_cors import CORS 
import requests
from dotenv import load_dotenv 
import time

# Carga las variables de entorno desde el archivo .env
load_dotenv()

app = Flask(__name__)
# Habilita CORS. En producción, especifica tus dominios permitidos para mayor seguridad:
# CORS(app, origins=["https://tudominio.com"])
CORS(app) 

# ================== CONFIGURACIÓN SEGURA DE API KEYS ==================
# Las claves se cargan de forma segura desde las variables de entorno.
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
HUGGING_FACE_API_TOKEN = os.getenv("HUGGING_FACE_API_TOKEN")

# ID del modelo de Hugging Face para generación de texto
# Puedes cambiarlo a otro modelo como "distilgpt2", "google/flan-t5-base", etc.
HF_TEXT_GEN_MODEL = "gpt2" # Este es un buen modelo general para empezar con texto.

# ================== RUTAS DE LA API ==================

@app.route('/api/generate-phrase', methods=['POST'])
def generate_phrase():
    """
    Genera una frase de meme usando la API de inferencia de Hugging Face.
    """
    if not HUGGING_FACE_API_TOKEN:
        print("Error: HUGGING_FACE_API_TOKEN no configurado.")
        return jsonify({"error": "La clave de Hugging Face no está configurada en el servidor."}), 500
    if not HF_TEXT_GEN_MODEL:
        print("Error: HF_TEXT_GEN_MODEL no configurado.")
        return jsonify({"error": "ID de modelo de Hugging Face para generación de texto no configurado."}), 500

    prompt = request.json.get('prompt', "Dame una frase corta y sarcástica para un meme.")

    HF_API_URL = f"https://api-inference.huggingface.co/models/{HF_TEXT_GEN_MODEL}"

    headers = {
        "Authorization": f"Bearer {HUGGING_FACE_API_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "inputs": prompt,
        "parameters": {
            "max_new_tokens": 30,
            "temperature": 0.8,
            "do_sample": True 
        }
    }

    try:
        print(f"Llamando a Hugging Face API para frase con prompt: '{prompt}'")
        response = requests.post(HF_API_URL, headers=headers, json=payload, timeout=20) # Añadido timeout
        response.raise_for_status() # Lanza un error para respuestas HTTP 4xx/5xx

        data = response.json()
        print(f"Respuesta de Hugging Face: {data}")
        
        if data and isinstance(data, list) and len(data) > 0 and 'generated_text' in data[0]:
            frase_generada = data[0]['generated_text'].strip()
            # Limpiar el prompt original si el modelo lo incluye en la respuesta.
            if frase_generada.startswith(prompt):
                # Intentamos eliminar el prompt solo si está al principio y no es toda la frase.
                if len(frase_generada) > len(prompt):
                    frase_generada = frase_generada[len(prompt):].strip()
                else: # Si solo generó el prompt, lo mantenemos como está.
                    pass 
            
            return jsonify({"phrase": frase_generada})
        else:
            print(f"Respuesta inesperada de Hugging Face: {data}")
            return jsonify({"error": "Respuesta inesperada de Hugging Face al generar la frase. Intenta con otro prompt."}), 500

    except requests.exceptions.Timeout:
        print("Error: La solicitud a Hugging Face API para generar la frase ha excedido el tiempo límite.")
        return jsonify({"error": "La IA está ocupada. Intenta generar la frase de nuevo en unos segundos."}), 504
    except requests.exceptions.RequestException as e:
        print(f"Error al llamar a la API de Hugging Face: {e}")
        return jsonify({"error": f"Error del servidor al generar la frase con Hugging Face: {e}. Revisa tu conexión o el token."}), 500
    except Exception as e:
        print(f"Error interno en generate_phrase: {e}")
        return jsonify({"error": f"Ocurrió un error inesperado al generar la frase: {e}"}), 500

@app.route('/api/generate-image', methods=['POST'])
def generate_image():
    """
    Genera una imagen de meme usando la API de Replicate.
    """
    if not REPLICATE_API_TOKEN:
        print("Error: REPLICATE_API_TOKEN no configurado.")
        return jsonify({"error": "La clave de Replicate no está configurada en el servidor."}), 500

    frase = request.json.get('frase')
    if not frase:
        print("Error: Frase no proporcionada para generar la imagen.")
        return jsonify({"error": "La frase no fue proporcionada para generar la imagen."}), 400

    headers = {
        "Authorization": f"Token {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json"
    }
    # Asegúrate de que esta 'version' sea la más actual o la que deseas usar.
    # Puedes encontrar las versiones en la página del modelo de Replicate (ej. Stable Diffusion).
    payload = {
        "version": "db21e45f3708b6a4a4ebd8f1761dcd44f297768c6ce410e58f6c4c8ef3b19d84", 
        "input": {"prompt": frase}
    }

    try:
        print(f"Iniciando generación de imagen con Replicate para frase: '{frase}'")
        # 1. Iniciar la predicción en Replicate
        prediction_res = requests.post("https://api.replicate.com/v1/predictions", headers=headers, json=payload, timeout=20) # Añadido timeout
        prediction_res.raise_for_status()
        prediction = prediction_res.json()
        status_url = prediction['urls']['get']
        print(f"Predicción iniciada. URL de estado: {status_url}")

        # 2. Polling (consultar el estado) para obtener el resultado
        image_url = None
        max_attempts = 60 # Intentos máximos de polling (60 * 1.5s = 90 segundos)
        attempts = 0

        while not image_url and attempts < max_attempts:
            print(f"Intento {attempts+1}/{max_attempts} de polling para {status_url}")
            status_res = requests.get(status_url, headers=headers, timeout=10) # Timeout para el polling
            status_res.raise_for_status()
            status_data = status_res.json()

            if status_data['status'] == "succeeded":
                if status_data.get('output') and isinstance(status_data['output'], list) and len(status_data['output']) > 0:
                    image_url = status_data['output'][0]
                    print(f"Imagen generada exitosamente: {image_url}")
                else:
                    print(f"Error: Replicate no devolvió URL de imagen válida. Datos: {status_data}")
                    raise ValueError("La API de Replicate no devolvió una URL de imagen válida en la salida.")
            elif status_data['status'] == "failed":
                error_msg = status_data.get('error', 'Error desconocido')
                print(f"La generación de imagen falló en Replicate: {error_msg}")
                raise Exception(f"La generación de imagen falló en Replicate: {error_msg}")
            
            attempts += 1
            if not image_url: 
                time.sleep(1.5) # Espera 1.5 segundos antes del siguiente intento

        if not image_url:
            print("Tiempo de espera agotado para la generación de la imagen.")
            return jsonify({"error": "La generación de la imagen tardó demasiado. Inténtalo de nuevo."}), 504
            
        return jsonify({"imageUrl": image_url})

    except requests.exceptions.Timeout:
        print("Error: La solicitud a Replicate API para generar la imagen ha excedido el tiempo límite.")
        return jsonify({"error": "La IA está ocupada o la conexión es lenta. Intenta generar la imagen de nuevo."}), 504
    except requests.exceptions.RequestException as e:
        print(f"Error al llamar a la API de Replicate: {e}")
        return jsonify({"error": f"Error del servidor al generar la imagen: {e}. Revisa tu conexión o el token."}), 500
    except Exception as e:
        print(f"Error interno en generate_image: {e}")
        return jsonify({"error": f"Ocurrió un error inesperado al generar la imagen: {e}"}), 500

if __name__ == '__main__':
    # Para ejecutar en desarrollo. En producción, usa un servidor WSGI como Gunicorn/Nginx.
    # 'host='0.0.0.0'' permite conexiones desde otras máquinas en tu red local (no solo localhost).
    app.run(debug=True, host='0.0.0.0', port=5000)