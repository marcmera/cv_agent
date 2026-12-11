import os
from dotenv import load_dotenv

load_dotenv() # carga el .env en variables de entorno

def leer(nombre: str, por_defecto: str | None = None) -> str:
    valor = os.environ.get(nombre, por_defecto) # Obtener el valor

    if not valor:
        valor = por_defecto

    if valor is None:
        raise RuntimeError(f'Falta la variable {nombre} en el .env')
    
    return valor

NOMBRE_SERVICIO  = leer('NOMBRE_SERVICIO', 'valor_por_defecto')
LIMITE = int(leer('LIMITE','10'))
PROVEEDOR = leer('PROVEEDOR', 'gemini')
MODELO = leer('MODELO','gemini-2.5-flash-lite')
GEMINI_API_KEY = leer("GEMINI_API_KEY")
ANTHROPIC_API_KEY = leer("ANTHROPIC_API_KEY", "")