import json
from datetime import date
from pathlib import Path
import time
from google.genai.errors import ServerError
from pydantic import ValidationError

from cv_agent.llm import llamar_modelo
from cv_agent.models import Oferta

CARPETA_PROMPTS = Path(__file__).parent / "prompts"


    # Lee prompts/<nombre>.txt y devuelve su contenido.
def cargar_prompt(nombre: str) -> str:
    return (CARPETA_PROMPTS / f"{nombre}.txt").read_text(encoding="utf-8")


    # Devuelve el fragmento entre la primera '{' y la última '}'.
def extraer_json(texto: str) -> str:
    inicio = texto.find("{")
    fin = texto.rfind("}")
    if inicio == -1 or fin == -1 or fin < inicio:
        raise ValueError("La respuesta no contiene un JSON")
    return texto[inicio : fin + 1]


    # Devuelve (sistema, usuario) listos para enviar al modelo.
def montar_mensajes(texto_oferta: str) -> tuple[str, str]:
    esquema = json.dumps(Oferta.model_json_schema(), ensure_ascii=False)
    hoy = date.today().strftime("%d/%m/%Y")
    sistema = (
        cargar_prompt("extraer_oferta")
        .replace("{esquema}", esquema)
        .replace("{hoy}", hoy)
    )
    usuario = f"<oferta>\n{texto_oferta}\n</oferta>"
    return sistema, usuario


    # Analiza el texto de una oferta y devuelve un objeto Oferta validado.

def analizar_oferta(texto_oferta: str, url: str | None = None, intentos: int = 3,) -> Oferta:
    if not texto_oferta.strip():
        raise ValueError("El texto de la oferta está vacío")

    sistema, usuario = montar_mensajes(texto_oferta)
    mensaje = usuario

    for intento in range(1, intentos + 1):
        # 1. Llamar al modelo y controlar errores del servidor
        try:
            respuesta = llamar_modelo(
                sistema,
                mensaje,
                max_tokens=2000,
                temperature=0.0
            )

        except ServerError as error:
            # Solo reintentamos errores 503
            if getattr(error, "code", None) != 503:
                raise
            if intento == intentos:
                raise
            espera = 2 ** intento
            print(
                f"Gemini no está disponible (503). "
                f"Reintentando en {espera} segundos..."
            )
            time.sleep(espera)
            continue

        # 2. Validar la respuesta del modelo
        try:
            datos = json.loads(extraer_json(respuesta))
            # Si el modelo ha envuelto los datos en "properties"
            if isinstance(datos.get("properties"), dict):
                datos = datos["properties"]
            oferta = Oferta.model_validate(datos)
            # La URL la incorpora el programa, no la IA
            oferta.url = url
            return oferta

        except (ValidationError, ValueError) as error:
            if intento == intentos:
                raise
            mensaje = (
                usuario
                + f"\n\nTu respuesta anterior fue:\n{respuesta}\n"
                + f"Y no era válida. Error:\n{error}\n"
                + "Corrígela y devuelve solo el JSON "
                "con los campos en el nivel superior."
            )

    raise RuntimeError("No se pudo analizar la oferta")
