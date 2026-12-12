#Tests de calidad sobre TU data/cv_maestro.json real (no llaman al modelo)
#Si fallan, el problema está en tus datos, no en el código: el CV saldrá pobre o con errores.
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from cv_agent.models import CV

RUTA_CV = Path(__file__).resolve().parents[1] / "data" / "cv_maestro.json"

pytestmark = pytest.mark.skipif(not RUTA_CV.exists(), reason="No existe data/cv_maestro.json")

FORMATO_FECHA = re.compile(r"^(\d{2}/)?\d{4}$")     # "2023" o "09/2023"


@pytest.fixture(scope="module")
def cv_real() -> CV:
    return CV.model_validate(json.loads(RUTA_CV.read_text(encoding="utf-8")))

# '09/2023' -> (2023, 9); '2023' -> (2023, 0)
def _clave(fecha: str) -> tuple[int, int]:
    if "/" in fecha:
        mes, anio = fecha.split("/")
        return int(anio), int(mes)
    return int(fecha), 0


def test_el_cv_valida_con_los_modelos(cv_real):
    assert cv_real.datos.nombre


def test_contacto_completo(cv_real):
    assert cv_real.datos.email and "@" in cv_real.datos.email, "Falta el email"
    assert cv_real.datos.telefono, "Falta el teléfono"
    assert re.fullmatch(r"\+?[\d ]{9,}", cv_real.datos.telefono), "El teléfono tiene un formato raro"


def test_todas_las_experiencias_tienen_logros(cv_real):
    sin_logros = [e.id for e in cv_real.experiencia if not e.logros]
    assert not sin_logros, f"Experiencias sin logros (saldrán vacías en el CV): {sin_logros}"


def test_ninguna_experiencia_tiene_mas_de_seis_logros(cv_real):
    largas = [e.id for e in cv_real.experiencia if len(e.logros) > 6]
    assert not largas, f"Demasiados logros (el CV solo usa 4 por experiencia): {largas}"


def test_hay_formacion_y_habilidades(cv_real):
    assert cv_real.formacion, "No hay formación"
    assert cv_real.habilidades, "No hay habilidades"


def test_habilidades_sin_duplicados(cv_real):
    repetidas = [n for n, veces in Counter(h.nombre for h in cv_real.habilidades).items() if veces > 1]
    assert not repetidas, f"Habilidades repetidas: {repetidas}"


def test_fechas_con_formato_valido(cv_real):
    elementos = [*cv_real.experiencia, *cv_real.formacion]
    for elemento in elementos:
        assert FORMATO_FECHA.match(elemento.fecha_inicio), f"{elemento.id}: fecha_inicio '{elemento.fecha_inicio}'"
        if elemento.fecha_fin is not None:
            assert FORMATO_FECHA.match(elemento.fecha_fin), f"{elemento.id}: fecha_fin '{elemento.fecha_fin}'"


def test_la_fecha_de_inicio_no_es_posterior_a_la_de_fin(cv_real):
    for elemento in [*cv_real.experiencia, *cv_real.formacion]:
        if elemento.fecha_fin is not None:
            assert _clave(elemento.fecha_inicio) <= _clave(elemento.fecha_fin), (
                f"{elemento.id}: empieza ({elemento.fecha_inicio}) después de acabar ({elemento.fecha_fin})"
            )


def test_los_proyectos_tienen_descripcion_y_tecnologias(cv_real):
    for proyecto in cv_real.proyectos:
        assert proyecto.descripcion.strip(), f"{proyecto.id}: sin descripción"
        assert proyecto.tecnologias, f"{proyecto.id}: sin tecnologías"
