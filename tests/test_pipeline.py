# Tests del pipeline. Usan un modelo FALSO: no llaman a la API ni gastan tokens
from datetime import date

import pytest
import json
from cv_agent import pipeline
from cv_agent.models import Carta, Oferta, Redaccion, Seleccion
from cv_agent.pipeline import (
    CARPETA_PROMPTS,
    analizar_oferta,
    bloque_ejemplos,
    cargar_prompt,
    cv_seleccionado_para_modelo,
    ensamblar_carta,
    extraer_json,
    llamar_y_validar,
    montar_mensajes,
    montar_mensajes_carta,
    montar_mensajes_redaccion,
    montar_mensajes_seleccion,
    redactar_carta,
    redactar_cv,
    seleccionar,
)

VALIDA = '{"puesto": "Mozo", "empresa": "Empresa X"}'


# -----------------------------------
# # extraer_json
# -----------------------------------

@pytest.mark.parametrize(
    "texto, esperado",
    [
        ('{"a": 1}', '{"a": 1}'),
        ('Aquí tienes: ```json {"a": 1} ```', '{"a": 1}'),
        ('texto {"a": {"b": 2}} fin', '{"a": {"b": 2}}'),
        ('```json\n{"a": 1}\n```', '{"a": 1}'),
    ],
)
def test_extraer_json(texto, esperado):
    assert extraer_json(texto) == esperado


@pytest.mark.parametrize("texto", ["sin json", "", "} al revés {"])
def test_extraer_json_sin_json_falla(texto):
    with pytest.raises(ValueError):
        extraer_json(texto)


# -----------------------------------
# Prompts: existen y están alineados con los modelos
# -----------------------------------

def _nombre_prompt_oferta() -> str:
    for nombre in ("extraer_oferta", "analizar_oferta"):
        if (CARPETA_PROMPTS / f"{nombre}.txt").exists():
            return nombre
    return "extraer_oferta"


PROMPTS = {
    _nombre_prompt_oferta(): Oferta,
    "seleccionar": Seleccion,
    "redactar_cv": Redaccion,
    "redactar_carta": Carta,
}


def _ejemplo_json(texto: str) -> str:
    lineas = [l.strip() for l in texto.splitlines() if l.strip().startswith('{"')]
    assert lineas, "el prompt no tiene un ejemplo de salida en una línea que empiece por {\""
    return lineas[-1]


@pytest.mark.parametrize("nombre", list(PROMPTS))
def test_prompt_existe_y_tiene_el_marcador_del_esquema(nombre):
    assert "{esquema}" in cargar_prompt(nombre)


def test_prompt_de_oferta_tiene_el_marcador_de_hoy():
    assert "{hoy}" in cargar_prompt(_nombre_prompt_oferta())

# Si cambias un modelo y olvidas el ejemplo del prompt, este test falla
@pytest.mark.parametrize("nombre, modelo", list(PROMPTS.items()))
def test_el_ejemplo_del_prompt_cumple_el_modelo(nombre, modelo):
    modelo.model_validate_json(_ejemplo_json(cargar_prompt(nombre)))


@pytest.mark.parametrize("nombre, modelo", list(PROMPTS.items()))
def test_el_prompt_menciona_todos_los_campos_del_modelo(nombre, modelo):
    texto = cargar_prompt(nombre)
    ausentes = [campo for campo in modelo.model_fields if campo not in texto]
    assert not ausentes, f"El prompt '{nombre}' no menciona los campos: {ausentes}"


# -----------------------------------
# Montaje de mensajes
# -----------------------------------

def test_montar_mensajes_sustituye_los_marcadores():
    sistema, usuario = montar_mensajes("Texto de la oferta")
    assert "{esquema}" not in sistema
    assert "{hoy}" not in sistema
    assert date.today().strftime("%d/%m/%Y") in sistema
    assert '"puesto"' in sistema                      # el esquema está insertado
    assert usuario == "<oferta>\nTexto de la oferta\n</oferta>"


def test_mensajes_de_seleccion(cv, oferta):
    sistema, usuario = montar_mensajes_seleccion(cv, oferta)
    assert "{esquema}" not in sistema
    assert "<cv>" in usuario and "</cv>" in usuario
    assert "<oferta>" in usuario and "</oferta>" in usuario
    assert "Empresa Ejemplo" in usuario # la oferta va en el mensaje
    assert "ana@ejemplo.com" not in usuario # datos personales fuera
    assert "Ana Prueba" not in usuario
    assert "1.500" not in usuario # el sueldo no sirve para elegir


def test_cv_seleccionado_solo_lleva_lo_elegido(cv, seleccion):
    datos = json.loads(cv_seleccionado_para_modelo(cv, seleccion))
    assert set(datos) == {"experiencia", "proyectos", "formacion", "habilidades"}
    assert [e["id"] for e in datos["experiencia"]] == ["exp1", "exp2"]
    assert all("perfiles" not in e for e in datos["experiencia"])
    assert datos["formacion"] == [
        {"titulo": "Técnico en Sistemas Microinformáticos y Redes", "centro": "Instituto Ejemplo"}
    ]
    assert datos["habilidades"] == ["Atención al cliente", "Python"]
    assert "exp3" not in json.dumps(datos)


def test_cv_seleccionado_respeta_el_orden_de_la_seleccion(cv, seleccion):
    invertida = seleccion.model_copy(update={"ids_experiencia": ["exp2", "exp1"]})
    datos = json.loads(cv_seleccionado_para_modelo(cv, invertida))
    assert [e["id"] for e in datos["experiencia"]] == ["exp2", "exp1"]


def test_mensajes_de_redaccion(cv, oferta, seleccion):
    sistema, usuario = montar_mensajes_redaccion(cv, oferta, seleccion)
    assert "{esquema}" not in sistema
    assert "<cv_seleccionado>" in usuario and "</cv_seleccionado>" in usuario
    assert "<oferta>" in usuario


@pytest.mark.parametrize("ejemplos", [None, []])
def test_bloque_ejemplos_vacio(ejemplos):
    assert bloque_ejemplos(ejemplos) == ""


def test_bloque_ejemplos_con_contenido():
    bloque = bloque_ejemplos(["Carta A", "Carta B"])
    assert "<ejemplos>" in bloque and "</ejemplos>" in bloque
    assert "Carta A" in bloque and "Carta B" in bloque
    assert bloque.count("<ejemplo>") == 2


def test_mensajes_de_carta_con_y_sin_ejemplos(cv, oferta, seleccion):
    sistema, sin = montar_mensajes_carta(cv, oferta, seleccion)
    assert "{esquema}" not in sistema
    assert "<cv_seleccionado>" in sin
    assert "<ejemplos>" not in sin

    _, con = montar_mensajes_carta(cv, oferta, seleccion, ["Carta de prueba"])
    assert "<ejemplos>" in con and "Carta de prueba" in con


# -----------------------------------
# # ensamblar_carta
# ----------------------------------- 

def test_saludo_neutro_y_firma(cv, oferta, carta):
    texto = ensamblar_carta(cv, oferta, carta)
    assert texto.startswith("Estimado equipo de selección de Empresa Ejemplo S.L.:")
    assert "señores" not in texto.lower()
    assert texto.endswith("Atentamente,\nAna Prueba")


def test_saludo_sin_empresa(cv, oferta, carta):
    sin_empresa = oferta.model_copy(update={"empresa": None})
    assert ensamblar_carta(cv, sin_empresa, carta).startswith("Estimado equipo de selección:")


def test_los_parrafos_se_normalizan(cv, oferta):
    carta = Carta(parrafos=["Uno\ncon salto   y espacios", "Dos"])
    assert "Uno con salto y espacios\n\nDos" in ensamblar_carta(cv, oferta, carta)


# -----------------------------------
# # llamar_y_validar (con modelo falso)
# -----------------------------------

def test_respuesta_valida_a_la_primera(llm_falso):
    llm = llm_falso([VALIDA])
    oferta = llamar_y_validar("sistema", "usuario", Oferta)
    assert oferta.puesto == "Mozo"
    assert len(llm.llamadas) == 1


def test_json_envuelto_en_bloque_de_codigo(llm_falso):
    llm_falso(["Aquí va:\n```json\n" + VALIDA + "\n```"])
    assert llamar_y_validar("s", "u", Oferta).empresa == "Empresa X"


def test_desenvuelve_properties(llm_falso):
    llm_falso(['{"properties": {"puesto": "Mozo", "empresa": "Empresa X"}}'])
    assert llamar_y_validar("s", "u", Oferta).puesto == "Mozo"


def test_reintenta_tras_una_respuesta_invalida(llm_falso):
    llm = llm_falso(["esto no es json", VALIDA])
    oferta = llamar_y_validar("s", "u", Oferta)
    assert oferta.puesto == "Mozo"
    assert len(llm.llamadas) == 2
    segundo = llm.llamadas[1]["usuario"]
    assert "Tu respuesta anterior" in segundo
    assert "esto no es json" in segundo


def test_falla_tras_agotar_los_intentos(llm_falso):
    llm = llm_falso(['{"empresa": "sin puesto"}'] * 3)
    with pytest.raises(ValueError):
        llamar_y_validar("s", "u", Oferta, intentos=3)
    assert len(llm.llamadas) == 3


def test_con_un_solo_intento_no_reintenta(llm_falso):
    llm = llm_falso(["mal"])
    with pytest.raises(ValueError):
        llamar_y_validar("s", "u", Oferta, intentos=1)
    assert len(llm.llamadas) == 1


def test_la_comprobacion_provoca_un_reintento(llm_falso):
    llm = llm_falso(['{"puesto": "Malo"}', '{"puesto": "Bueno"}'])

    def comprobar(oferta):
        if oferta.puesto == "Malo":
            raise ValueError("puesto no permitido")

    oferta = llamar_y_validar("s", "u", Oferta, comprobacion=comprobar)
    assert oferta.puesto == "Bueno"
    assert "puesto no permitido" in llm.llamadas[1]["usuario"]


# -----------------------------------
# # analizar_oferta
# -----------------------------------

def test_analizar_oferta_con_texto_vacio():
    with pytest.raises(ValueError, match="vacío"):
        analizar_oferta("   ")


def test_analizar_oferta_pone_la_url_del_programa(llm_falso, texto_oferta):
    llm_falso([VALIDA])
    oferta = analizar_oferta(texto_oferta, url="https://ejemplo.com/oferta")
    assert oferta.url == "https://ejemplo.com/oferta"


def test_analizar_oferta_ignora_la_url_inventada_por_el_modelo(llm_falso, texto_oferta):
    llm_falso(['{"puesto": "Mozo", "url": "https://inventada.com"}'])
    assert analizar_oferta(texto_oferta).url is None


# -----------------------------------
# # seleccionar, redactar_cv, redactar_carta
# -----------------------------------

def test_seleccionar_valida(llm_falso, cv, oferta, seleccion):
    llm_falso([seleccion.model_dump_json()])
    assert seleccionar(cv, oferta) == seleccion


def test_seleccionar_reintenta_si_el_modelo_inventa_ids(llm_falso, cv, oferta, seleccion):
    mala = seleccion.model_copy(update={"ids_experiencia": ["exp1", "exp9"]})
    llm = llm_falso([mala.model_dump_json(), seleccion.model_dump_json()])
    assert seleccionar(cv, oferta) == seleccion
    assert "exp9" in llm.llamadas[1]["usuario"]


@pytest.mark.skipif(
    not hasattr(pipeline, "comprobar_minimos"),
    reason="Tu pipeline no tiene comprobar_minimos",
)
def test_seleccionar_rechaza_una_seleccion_vacia(llm_falso, cv, oferta, seleccion):
    vacia = Seleccion(perfil="atencion_cliente")
    llm = llm_falso([vacia.model_dump_json(), seleccion.model_dump_json()])
    assert seleccionar(cv, oferta) == seleccion
    assert "ids_experiencia está vacío" in llm.llamadas[1]["usuario"]


def test_redactar_cv_reintenta_si_el_modelo_inventa_una_cifra(
    llm_falso, cv, oferta, seleccion, redaccion
):
    mala = redaccion.model_copy(deep=True)
    mala.experiencia[0].logros.append("Atendí a 200 clientes al día")
    llm = llm_falso([mala.model_dump_json(), redaccion.model_dump_json()])
    assert redactar_cv(cv, oferta, seleccion) == redaccion
    assert "cifras" in llm.llamadas[1]["usuario"]


def test_redactar_carta_reintenta_si_empieza_con_saludo(
    llm_falso, cv, oferta, seleccion, carta
):
    mala = Carta(parrafos=["Estimados señores. " + carta.parrafos[0], *carta.parrafos[1:]])
    llm = llm_falso([mala.model_dump_json(), carta.model_dump_json()])
    assert redactar_carta(cv, oferta, seleccion) == carta
    assert "saludo" in llm.llamadas[1]["usuario"]


def test_redactar_carta_envia_los_ejemplos(llm_falso, cv, oferta, seleccion, carta):
    llm = llm_falso([carta.model_dump_json()])
    redactar_carta(cv, oferta, seleccion, ejemplos=["Carta de ejemplo aprobada"])
    assert "Carta de ejemplo aprobada" in llm.llamadas[0]["usuario"]
