import json
import time
from datetime import date
from pathlib import Path

from google.genai.errors import ServerError
from pydantic import ValidationError

from cv_agent.render import generar_documentos
from cv_agent.llm import llamar_modelo
from cv_agent.models import (
    CV,
    Carta,
    Oferta,
    Redaccion,
    Seleccion,
    comprobar_carta,
    comprobar_redaccion,
    comprobar_seleccion,
)

CARPETA_PROMPTS = Path(__file__).parent / "prompts"
RUTA_CV = Path(__file__).resolve().parents[2] / "data" / "cv_maestro.json" # la raíz está 2 niveles por encima

# Campos de la oferta que no sirven para decidir qué partes del CV destacar
CAMPOS_OFERTA_IRRELEVANTES = {
    "url", "sueldo", "horario", "beneficios", "fecha_publicacion",
    "tipo_contrato", "jornada", "modalidad", "ubicacion",
}

# -----------------------------------
# AYUDANTES GENERALES
# -----------------------------------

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

    # Llama al modelo, extrae el JSON, lo valida con `modelo_salida` y reintenta si falla.
def llamar_y_validar(sistema: str, usuario: str, modelo_salida, comprobacion = None, intentos: int = 3, max_tokens: int = 2000):
    mensaje = usuario
    for intento in range (1, intentos + 1):
        # 1. Llamar al modelo y controlar errores del servidor
        try:
            respuesta = llamar_modelo(
                sistema, mensaje, max_tokens=max_tokens, temperature=0.0
            )
        except ServerError as error:
            # Solo reintentamos errores 503
            if getattr(error, "code", None) != 503 or intento == intentos:
                raise
            espera = 2 ** intento
            print(f"Servidor no disponible (503). Reintentando en {espera} segundos...")
            time.sleep(espera)
            continue
        # 2. Validar la respuesta del modelo
        try:
            datos = json.loads(extraer_json(respuesta))
            # Si el modelo ha envuelto los datos en "properties", los sacamos
            if isinstance(datos.get("properties"), dict):
                datos = datos["properties"]
            resultado = modelo_salida.model_validate(datos)
            if comprobacion is not None:
                comprobacion(resultado)
            return resultado

        except (ValidationError, ValueError) as error:
            if intento == intentos:
                raise
            mensaje = (
                usuario
                + f"\n\nTu respuesta anterior fue:\n{respuesta}\n"
                + f"Y no era válida. Error:\n{error}\n"
                + "Corrígela y devuelve solo el JSON con los campos en el nivel superior."
            )

    raise RuntimeError("No se pudo obtener una respuesta válida del modelo")

# -----------------------------------
# ANALIZAR LA OFERTA
# -----------------------------------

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
def analizar_oferta(texto_oferta: str, url: str | None = None, intentos: int = 3) -> Oferta:
    if not texto_oferta.strip():
        raise ValueError("El texto de la oferta está vacío")

    sistema, usuario = montar_mensajes(texto_oferta)
    oferta = llamar_y_validar(sistema, usuario, Oferta, intentos=intentos)
    oferta.url = url        # la URL la pone el programa, nunca el modelo
    return oferta

# -----------------------------------
# SELECCIONAR QUÉ PARTES DEL CV USAR
# -----------------------------------

# Lee el CV maestro (JSON) y lo valida con el modelo CV
def cargar_cv(ruta: Path | str = RUTA_CV) -> CV:
    with open(ruta, encoding="utf-8") as f:
        return CV.model_validate(json.load(f))

# CV en JSON sin la sección de datos personales
def cv_para_modelo(cv: CV) -> str:
    return cv.model_dump_json(exclude={"datos"})

# Oferta en JSON solo con los campos útiles para elegir qué destacar
def oferta_para_modelo(oferta: Oferta) -> str:
    return oferta.model_dump_json(exclude=CAMPOS_OFERTA_IRRELEVANTES, exclude_none=True)


# Devuelve (sistema, usuario) para la selección
def montar_mensajes_seleccion(cv: CV, oferta: Oferta) -> tuple[str, str]:
    esquema = json.dumps(Seleccion.model_json_schema(), ensure_ascii=False)
    sistema = cargar_prompt("seleccionar").replace("{esquema}", esquema)
    usuario = (
        f"<cv>\n{cv_para_modelo(cv)}\n</cv>\n\n"
        f"<oferta>\n{oferta_para_modelo(oferta)}\n</oferta>"
    )
    return sistema, usuario

    # Falla si la selección está vacía en secciones donde el CV sí tiene contenido
def comprobar_minimos(seleccion: Seleccion, cv: CV) -> None:
    problemas = []
    if cv.experiencia and not seleccion.ids_experiencia:
        problemas.append(
            "ids_experiencia está vacío, pero el CV tiene experiencias: "
            "incluye al menos la más relevante o, si ninguna lo es, la más reciente"
        )
    if cv.formacion and not seleccion.ids_formacion:
        problemas.append(
            "ids_formacion está vacío, pero el CV tiene formación: incluye al menos una"
        )
    if problemas:
        raise ValueError("Selección incompleta: " + "; ".join(problemas))


# Elige qué elementos del CV usar para esta oferta (solo ids, nunca texto)
def seleccionar(cv: CV, oferta: Oferta, intentos: int = 3) -> Seleccion:
    sistema, usuario = montar_mensajes_seleccion(cv, oferta)

    def comprobar(seleccion: Seleccion) -> None:
        comprobar_seleccion(seleccion, cv)    # ids y habilidades que existen
        comprobar_minimos(seleccion, cv)      # no vacío donde el CV tiene contenido
    return llamar_y_validar(
        sistema,
        usuario,
        Seleccion,
        comprobacion=comprobar,
        intentos=intentos,
        max_tokens=1500,
    )

# -----------------------------------
# REDACTAR EL CV ADAPTADO
# -----------------------------------

# JSON con solo los elementos elegidos, en el orden de la selección
def cv_seleccionado_para_modelo(cv: CV, seleccion: Seleccion) -> str:
    exp_por_id = {e.id: e for e in cv.experiencia}
    pro_por_id = {p.id: p for p in cv.proyectos}
    for_por_id = {f.id: f for f in cv.formacion}

    datos = {
        "experiencia": [
            exp_por_id[i].model_dump(mode="json", exclude={"perfiles"})
            for i in seleccion.ids_experiencia
        ],
        "proyectos": [
            pro_por_id[i].model_dump(mode="json", exclude={"perfiles", "url"})
            for i in seleccion.ids_proyectos
        ],
        "formacion": [
            {"titulo": for_por_id[i].titulo, "centro": for_por_id[i].centro}
            for i in seleccion.ids_formacion
        ],
        "habilidades": seleccion.habilidades_destacadas,
    }
    return json.dumps(datos, ensure_ascii=False)

# Devuelve (sistema, usuario) para redactar el CV
def montar_mensajes_redaccion(
    cv: CV, 
    oferta: Oferta, 
    seleccion: Seleccion
) -> tuple[str, str]:
    esquema = json.dumps(Redaccion.model_json_schema(), ensure_ascii=False)
    sistema = cargar_prompt("redactar_cv").replace("{esquema}", esquema)
    usuario = (
        f"<cv_seleccionado>\n{cv_seleccionado_para_modelo(cv, seleccion)}\n</cv_seleccionado>\n\n"
        f"<oferta>\n{oferta_para_modelo(oferta)}\n</oferta>"
    )
    return sistema, usuario

# Redacta resumen, logros y descripciones a partir de lo seleccionado, sin inventar
def redactar_cv(
    cv: CV, 
    oferta: Oferta, 
    seleccion: Seleccion, 
    intentos: int = 3
) -> Redaccion:
    sistema, usuario = montar_mensajes_redaccion(cv, oferta, seleccion)
    return llamar_y_validar(
        sistema,
        usuario,
        Redaccion,
        comprobacion=lambda redaccion: comprobar_redaccion(redaccion, cv, seleccion, oferta),
        intentos=intentos,
        max_tokens=2500,
    )

# -----------------------------------
# CARTA DE PRESENTACIÓN
# -----------------------------------

# Bloque <ejemplos> para el prompt; vacío si no hay ejemplos
def bloque_ejemplos(ejemplos: list[str] | None) -> str:
    if not ejemplos:
        return ""
    cuerpo = "\n".join(f"<ejemplo>\n{e}\n</ejemplo>" for e in ejemplos)
    return f"\n\n<ejemplos>\n{cuerpo}\n</ejemplos>"

# Devuelve (sistema, usuario) para redactar la carta
def montar_mensajes_carta(
    cv: CV,
    oferta: Oferta,
    seleccion: Seleccion,
    ejemplos: list[str] | None = None,
) -> tuple[str, str]:
    esquema = json.dumps(Carta.model_json_schema(), ensure_ascii=False)
    sistema = cargar_prompt("redactar_carta").replace("{esquema}", esquema)
    usuario = (
        f"<cv_seleccionado>\n{cv_seleccionado_para_modelo(cv, seleccion)}\n</cv_seleccionado>\n\n"
        f"<oferta>\n{oferta_para_modelo(oferta)}\n</oferta>"
        f"{bloque_ejemplos(ejemplos)}"
    )
    return sistema, usuario

# Redacta el cuerpo de la carta (solo párrafos) sin inventar datos
def redactar_carta(
    cv: CV,
    oferta: Oferta,
    seleccion: Seleccion,
    ejemplos: list[str] | None = None,
    intentos: int = 3,
) -> Carta:
    sistema, usuario = montar_mensajes_carta(cv, oferta, seleccion, ejemplos)
    return llamar_y_validar(
        sistema,
        usuario,
        Carta,
        comprobacion=lambda carta: comprobar_carta(carta, cv, seleccion, oferta),
        intentos=intentos,
        max_tokens=1500,
    )

# Carta final: saludo y firma los pone el código, los párrafos el modelo
def ensamblar_carta(cv: CV, oferta: Oferta, carta: Carta) -> str:
    saludo = (
        f"Estimado equipo de selección de {oferta.empresa}:"
        if oferta.empresa
        else "Estimado equipo de selección:"
    )
    cuerpo = "\n\n".join(" ".join(p.split()) for p in carta.parrafos)
    return f"{saludo}\n\n{cuerpo}\n\nAtentamente,\n{cv.datos.nombre}"

# -----------------------------------
# CANDIDATURA COMPLETA (de la oferta a los PDF)
# -----------------------------------

# Flujo completo: analiza la oferta, selecciona, redacta CV y carta y genera los PDF
def generar_candidatura(
    texto_oferta: str,
    url: str | None = None,
    ejemplos: list[str] | None = None,
) -> Path:
    cv = cargar_cv()
    oferta = analizar_oferta(texto_oferta, url=url)
    seleccion = seleccionar(cv, oferta)
    redaccion = redactar_cv(cv, oferta, seleccion)
    carta = redactar_carta(cv, oferta, seleccion, ejemplos)
    texto_carta = ensamblar_carta(cv, oferta, carta)
    carpeta = generar_documentos(cv, oferta, seleccion, redaccion, carta, texto_carta)
    print(f"Documentos generados en: {carpeta}")
    return carpeta

# Avisa de lo que hará que el CV salga pobre por falta de datos en cv_maestro.json
def avisar_datos_escasos(cv: CV, seleccion: Seleccion) -> None:
    avisos = []
    if not cv.datos.email:
        avisos.append("falta el email en 'datos'")
    exp_cv = {e.id: e for e in cv.experiencia}
    for i in seleccion.ids_experiencia:
        if i in exp_cv and not exp_cv[i].logros:
            avisos.append(f"la experiencia '{exp_cv[i].puesto}' ({i}) no tiene logros")
    if not seleccion.habilidades_destacadas:
        avisos.append("no hay habilidades seleccionadas (¿faltan en el CV maestro?)")
    if not seleccion.ids_proyectos and not cv.proyectos:
        avisos.append("el CV maestro no tiene proyectos")
    for aviso in avisos:
        print(f"AVISO: {aviso}")

# Flujo completo: analiza la oferta, selecciona, redacta CV y carta y genera los PDF
def generar_candidatura(
    texto_oferta: str,
    url: str | None = None,
    ejemplos: list[str] | None = None,
) -> Path:
    cv = cargar_cv()
    oferta = analizar_oferta(texto_oferta, url=url)
    seleccion = seleccionar(cv, oferta)
    avisar_datos_escasos(cv, seleccion)
    redaccion = redactar_cv(cv, oferta, seleccion)
    carta = redactar_carta(cv, oferta, seleccion, ejemplos)
    texto_carta = ensamblar_carta(cv, oferta, carta)
    carpeta = generar_documentos(cv, oferta, seleccion, redaccion, carta, texto_carta)
    print(f"Documentos generados en: {carpeta}")
    return carpeta