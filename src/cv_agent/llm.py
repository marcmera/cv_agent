from google import genai
from anthropic import Anthropic
from cv_agent import config

# Clientes
_cliente_gemini = genai.Client(
    api_key=config.GEMINI_API_KEY
)
_cliente_anthropic = Anthropic(
    api_key=config.ANTHROPIC_API_KEY
)


def llamar_modelo(sistema:str, usuario:str, max_tokens:int = 1000, temperature: float | None = 0.0) -> str:
    if config.PROVEEDOR == "gemini":
        respuesta = _cliente_gemini.models.generate_content(
            model=config.MODELO,
            contents=usuario, # petición concreta
            config={
                "system_instruction": sistema, # instrucciones fijas de comportamiento
                "max_output_tokens": max_tokens, # tope de tokens de la respuesta
                "temperature": temperature # controla la variacion de la respuesta 
            }
        )
        return respuesta.text # la respuesta es el texto
    
    elif config.PROVEEDOR == 'anthropic':
        respuesta = _cliente_anthropic.messages.create(
            model= config.MODELO,
            max_tokens= max_tokens, # tope de tokens de la respuesta
            temperature = temperature, # controla la variacion de la respuesta 
            system = sistema, # instrucciones fijas de comportamiento
            messages= [{'role': 'user', 'content': usuario}], # petición concreta
        )
        return respuesta.content[0].text # la respuesta es una lista de bloques, el primero es el texto
    raise ValueError(f"Proveedor no soportado: {config.PROVEEDOR}")