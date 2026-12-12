# Tests de los esquemas (models.py): validación de datos y de la selección
from datetime import date

import pytest
from pydantic import ValidationError

from cv_agent.models import CV, Oferta, Seleccion, comprobar_seleccion


# -----------------------------------
# CV maestro
# -----------------------------------

def test_cv_valido(cv):
    assert cv.datos.nombre == "Ana Prueba"
    assert len(cv.experiencia) == 3
    assert len(cv.formacion) == 2


def test_nombre_vacio_falla(datos_cv):
    datos_cv["datos"]["nombre"] = ""
    with pytest.raises(ValidationError):
        CV.model_validate(datos_cv)


def test_ids_repetidos_en_la_misma_seccion(datos_cv):
    datos_cv["experiencia"][1]["id"] = "exp1"
    with pytest.raises(ValidationError, match="ids repetidos"):
        CV.model_validate(datos_cv)


def test_ids_repetidos_entre_secciones(datos_cv):
    datos_cv["proyectos"][0]["id"] = "for1"
    with pytest.raises(ValidationError, match="ids repetidos"):
        CV.model_validate(datos_cv)


def test_nivel_de_habilidad_invalido(datos_cv):
    datos_cv["habilidades"][0]["nivel"] = "experto_galactico"
    with pytest.raises(ValidationError):
        CV.model_validate(datos_cv)


def test_perfil_invalido_en_experiencia(datos_cv):
    datos_cv["experiencia"][0]["perfiles"] = ["astronauta"]
    with pytest.raises(ValidationError):
        CV.model_validate(datos_cv)


def test_experiencia_en_curso_no_tiene_fecha_fin(datos_cv):
    datos_cv["experiencia"][0]["fecha_fin"] = None
    cv = CV.model_validate(datos_cv)
    assert cv.experiencia[0].fecha_fin is None


# -----------------------------------
# Oferta
# -----------------------------------

def test_oferta_requiere_puesto():
    with pytest.raises(ValidationError):
        Oferta()


def test_oferta_valores_por_defecto():
    oferta = Oferta(puesto="x")
    assert oferta.empresa is None
    assert oferta.funciones == []
    assert oferta.requisitos_imprescindibles == []
    assert oferta.tecnologias == []
    assert oferta.url is None


def test_oferta_listas_no_se_comparten_entre_instancias():
    primera = Oferta(puesto="x")
    primera.funciones.append("algo")
    segunda = Oferta(puesto="y")
    assert segunda.funciones == []


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("11/12/2026", date(2026, 12, 11)),
        ("2026-12-11", date(2026, 12, 11)),
        ("  01/03/2026  ", date(2026, 3, 1)),
    ],
)
def test_fecha_acepta_los_dos_formatos(texto, esperado):
    assert Oferta(puesto="x", fecha_publicacion=texto).fecha_publicacion == esperado


def test_fecha_acepta_objeto_date():
    oferta = Oferta(puesto="x", fecha_publicacion=date(2026, 12, 11))
    assert oferta.fecha_publicacion == date(2026, 12, 11)


@pytest.mark.parametrize("valor", [None, "", "   "])
def test_fecha_vacia_es_none(valor):
    assert Oferta(puesto="x", fecha_publicacion=valor).fecha_publicacion is None


@pytest.mark.parametrize("valor", ["ayer", "hace 3h", "31/02/2026", "2026/12/11"])
def test_fecha_invalida_falla(valor):
    with pytest.raises(ValidationError):
        Oferta(puesto="x", fecha_publicacion=valor)


@pytest.mark.parametrize("tono", ["formal", "cercano", "tecnico", None])
def test_tono_valido(tono):
    assert Oferta(puesto="x", tono=tono).tono == tono


def test_tono_fuera_de_la_lista_falla():
    with pytest.raises(ValidationError):
        Oferta(puesto="x", tono="profesional")


# -----------------------------------
# Selección
# -----------------------------------

def test_seleccion_perfil_invalido():
    with pytest.raises(ValidationError):
        Seleccion(perfil="astronauta")


def test_seleccion_valida_pasa(cv, seleccion):
    comprobar_seleccion(seleccion, cv)    # no debe lanzar nada


def test_id_de_experiencia_inventado(cv, seleccion):
    mala = seleccion.model_copy(update={"ids_experiencia": ["exp1", "exp9"]})
    with pytest.raises(ValueError, match="exp9"):
        comprobar_seleccion(mala, cv)


def test_id_de_formacion_inventado(cv, seleccion):
    mala = seleccion.model_copy(update={"ids_formacion": ["for9"]})
    with pytest.raises(ValueError, match="for9"):
        comprobar_seleccion(mala, cv)


def test_id_de_proyecto_inventado(cv, seleccion):
    mala = seleccion.model_copy(update={"ids_proyectos": ["pro9"]})
    with pytest.raises(ValueError, match="pro9"):
        comprobar_seleccion(mala, cv)


def test_habilidad_inventada(cv, seleccion):
    mala = seleccion.model_copy(update={"habilidades_destacadas": ["Rust"]})
    with pytest.raises(ValueError, match="Rust"):
        comprobar_seleccion(mala, cv)

# Los nombres deben coincidir exactamente con los del CV
def test_habilidad_con_otra_ortografia_se_rechaza(cv, seleccion):
    mala = seleccion.model_copy(update={"habilidades_destacadas": ["atencion al cliente"]})
    with pytest.raises(ValueError):
        comprobar_seleccion(mala, cv)


def test_seleccion_acumula_todos_los_problemas(cv, seleccion):
    mala = seleccion.model_copy(
        update={"ids_experiencia": ["exp9"], "habilidades_destacadas": ["Rust"]}
    )
    with pytest.raises(ValueError) as error:
        comprobar_seleccion(mala, cv)
    mensaje = str(error.value)
    assert "exp9" in mensaje and "Rust" in mensaje