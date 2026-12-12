# Tests con el modelo REAL. Consumen tokens, por eso están desactivados por defecto.
# Actívalos en PowerShell con $env:RUN_LLM_TESTS="1"; pytest -m llm -s

import os
from datetime import date, timedelta

import pytest

from cv_agent.pipeline import (
    analizar_oferta,
    ensamblar_carta,
    redactar_carta,
    redactar_cv,
    seleccionar,
)

pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(
        os.environ.get("RUN_LLM_TESTS") != "1",
        reason="Consume tokens: actívalo con RUN_LLM_TESTS=1",
    ),
]


def test_flujo_completo_con_el_modelo_real(cv, texto_oferta):
    url = "https://ejemplo.com/oferta"

    # 1. Análisis de la oferta (con ruido de web incluido)
    oferta = analizar_oferta(texto_oferta, url=url)
    assert oferta.puesto
    assert oferta.url == url
    assert oferta.fecha_publicacion in (date.today(), date.today() - timedelta(days=1))
    assert "2000" not in (oferta.sueldo or ""), "Mezcló el sueldo de una oferta similar"

    # 2. Selección: solo ids reales y nada vacío donde el CV tiene contenido
    seleccion = seleccionar(cv, oferta)
    assert set(seleccion.ids_experiencia) <= {e.id for e in cv.experiencia}
    assert seleccion.ids_experiencia
    assert seleccion.ids_formacion

    # 3. Redacción del CV: mismos ids y mismo orden que la selección
    redaccion = redactar_cv(cv, oferta, seleccion)
    assert [e.id for e in redaccion.experiencia] == seleccion.ids_experiencia
    assert redaccion.resumen.strip()

    # 4. Carta
    carta = redactar_carta(cv, oferta, seleccion)
    assert 3 <= len(carta.parrafos) <= 4
    texto = ensamblar_carta(cv, oferta, carta)
    assert "señores" not in texto.lower()
    assert texto.endswith("Ana Prueba")


def test_una_oferta_de_datos_cambia_la_seleccion(cv, texto_oferta, texto_oferta_datos):
    almacen = seleccionar(cv, analizar_oferta(texto_oferta))
    datos = seleccionar(cv, analizar_oferta(texto_oferta_datos))

    assert datos.perfil in {"ia", "informatica"}
    assert (datos.perfil, datos.ids_proyectos, datos.habilidades_destacadas) != (
        almacen.perfil,
        almacen.ids_proyectos,
        almacen.habilidades_destacadas,
    ), "La selección es idéntica para dos ofertas muy distintas: el prompt no discrimina"
