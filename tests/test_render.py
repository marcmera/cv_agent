# Tests de render.py: ayudantes, ensamblado de datos, plantillas HTML y generación de PDF
from datetime import date

import pytest

from cv_agent.pipeline import ensamblar_carta
from cv_agent.render import (
    ensamblar_cv,
    fecha_larga,
    generar_documentos,
    html_a_pdf,
    periodo,
    renderizar,
    slug,
)


# -----------------------------------
# Ayudantes
# -----------------------------------

@pytest.mark.parametrize(
    "inicio, fin, esperado",
    [
        ("09/2025", "06/2026", "09/2025 \u2013 06/2026"),
        ("2023", "2023", "2023"),
        ("09/2023", "09/2023", "09/2023"),
        ("2024", None, "2024 \u2013 Actualidad"),
    ],
)
def test_periodo(inicio, fin, esperado):
    assert periodo(inicio, fin) == esperado


@pytest.mark.parametrize(
    "fecha, esperado",
    [
        (date(2026, 12, 12), "12 de diciembre de 2026"),
        (date(2027, 1, 1), "1 de enero de 2027"),
    ],
)
def test_fecha_larga(fecha, esperado):
    assert fecha_larga(fecha) == esperado


def test_slug_quita_puntos_y_mayusculas():
    assert slug("Naturcota S.L.") == "naturcota_s_l"


def test_slug_quita_acentos_y_respeta_el_maximo():
    texto = "Mozo/a de almacén y Mantenimiento con funciones de repartidor"
    assert slug(texto, 30) == "mozo_a_de_almacen_y_mantenimie"


def test_slug_con_eñes_y_cedillas():
    assert slug("Ñandú Çedilla") == "nandu_cedilla"


@pytest.mark.parametrize("texto", ["!!!", "", "   "])
def test_slug_vacio_devuelve_un_nombre_por_defecto(texto):
    assert slug(texto) == "oferta"


def test_slug_limita_la_longitud():
    assert len(slug("a" * 100)) == 40


# -----------------------------------
# ensamblar_cv
# -----------------------------------

def test_ensamblar_cv_hechos_del_cv_y_texto_del_modelo(cv, seleccion, redaccion):
    datos = ensamblar_cv(cv, seleccion, redaccion)

    assert datos["resumen"] == redaccion.resumen
    assert len(datos["experiencia"]) == 2          # exp3 no estaba seleccionada

    e1, e2 = datos["experiencia"]
    assert (e1["puesto"], e1["empresa"]) == ("Dependiente", "Tienda Ejemplo")
    assert e1["periodo"] == "09/2025 \u2013 06/2026"
    assert e1["logros"] == ["Atendí a clientes en mostrador", "Abrí y cerré el local"]
    assert e2["periodo"] == "09/2023 \u2013 11/2023"

    assert datos["formacion"] == [
        {
            "titulo": "Técnico en Sistemas Microinformáticos y Redes",
            "centro": "Instituto Ejemplo",
            "periodo": "2020 \u2013 2022",
        }
    ]
    assert datos["proyectos"][0]["nombre"] == "Clasificador de ejemplo"
    assert datos["proyectos"][0]["descripcion"] == redaccion.proyectos[0].descripcion
    assert datos["proyectos"][0]["tecnologias"] == ["Python", "scikit-learn"]
    assert datos["habilidades"] == ["Atención al cliente", "Python"]
    assert datos["idiomas"] == ["Castellano (Nativo)", "Inglés (B2)"]


def test_ensamblar_cv_contacto_completo(cv, seleccion, redaccion):
    contacto = ensamblar_cv(cv, seleccion, redaccion)["contacto"]
    assert contacto == ["Barcelona", "ana@ejemplo.com", "+34 600 000 000", "GitHub: anaprueba"]


def test_ensamblar_cv_omite_el_contacto_vacio(cv, seleccion, redaccion):
    sin = cv.model_copy(deep=True)
    sin.datos.telefono = None
    sin.datos.email = ""
    assert ensamblar_cv(sin, seleccion, redaccion)["contacto"] == ["Barcelona", "GitHub: anaprueba"]


def test_si_el_modelo_omite_una_experiencia_sus_logros_quedan_vacios(cv, seleccion, redaccion):
    r = redaccion.model_copy(deep=True)
    r.experiencia.pop()
    assert ensamblar_cv(cv, seleccion, r)["experiencia"][1]["logros"] == []


def test_si_el_modelo_omite_un_proyecto_se_usa_la_descripcion_original(cv, seleccion, redaccion):
    r = redaccion.model_copy(deep=True)
    r.proyectos = []
    descripcion = ensamblar_cv(cv, seleccion, r)["proyectos"][0]["descripcion"]
    assert descripcion == "Modelo de clasificación entrenado con scikit-learn"


# -----------------------------------
# Plantillas HTML
# -----------------------------------

def test_plantilla_del_cv(cv, seleccion, redaccion):
    html = renderizar("cv.html", **ensamblar_cv(cv, seleccion, redaccion))
    esperados = [
        "Ana Prueba", "Dependiente", "Tienda Ejemplo", "Atendí a clientes en mostrador",
        "Clasificador de ejemplo", "Técnico en Sistemas Microinformáticos y Redes",
        "Castellano (Nativo)", "Experiencia", "Proyectos", "Formación", "Habilidades", "Idiomas",
    ]
    for texto in esperados:
        assert texto in html, f"Falta '{texto}' en el HTML del CV"
    assert "{{" not in html and "{%" not in html


def test_plantilla_del_cv_escapa_el_html(cv, seleccion, redaccion):
    r = redaccion.model_copy(deep=True)
    r.experiencia[0].logros = ["I+D <script>alert(1)</script> & más"]
    html = renderizar("cv.html", **ensamblar_cv(cv, seleccion, r))
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "&amp;" in html


def test_plantilla_del_cv_omite_las_secciones_vacias(cv, seleccion, redaccion):
    sin_proyectos = seleccion.model_copy(update={"ids_proyectos": []})
    r = redaccion.model_copy(deep=True)
    r.proyectos = []
    html = renderizar("cv.html", **ensamblar_cv(cv, sin_proyectos, r))
    assert "<h2>Proyectos</h2>" not in html
    assert "<h2>Experiencia</h2>" in html


def test_plantilla_de_la_carta(cv, oferta, carta):
    texto = ensamblar_carta(cv, oferta, carta)
    bloques = texto.split("\n\n")
    html = renderizar(
        "carta.html",
        datos=cv.datos,
        contacto=["Barcelona"],
        lugar_fecha="Barcelona, 12 de diciembre de 2026",
        bloques=bloques,
    )
    assert "Estimado equipo de selección" in html
    assert "Barcelona, 12 de diciembre de 2026" in html
    assert "Ana Prueba" in html
    assert html.count("<p>") == len(bloques)


# -----------------------------------
# PDF (necesita Playwright y Chromium instalados)
# -----------------------------------

@pytest.fixture(scope="module")
def chromium(tmp_path_factory):
    try:
        html_a_pdf("<html><body>x</body></html>", tmp_path_factory.mktemp("pdf") / "t.pdf")
    except Exception as error:      # sin Playwright o sin Chromium descargado
        pytest.skip(f"Playwright/Chromium no disponible: {error}")


@pytest.mark.pdf
def test_html_a_pdf_crea_un_pdf_y_la_carpeta(chromium, tmp_path):
    ruta = tmp_path / "subcarpeta" / "prueba.pdf"
    html_a_pdf("<html><body><h1>Hola</h1></body></html>", ruta)
    assert ruta.read_bytes().startswith(b"%PDF")


@pytest.mark.pdf
def test_generar_documentos_crea_todos_los_ficheros(
    chromium, tmp_path, cv, oferta, seleccion, redaccion, carta
):
    texto = ensamblar_carta(cv, oferta, carta)
    carpeta = generar_documentos(
        cv, oferta, seleccion, redaccion, carta, texto, carpeta_base=tmp_path
    )

    assert carpeta.parent == tmp_path
    assert carpeta.name.startswith(date.today().isoformat())
    for nombre in (
        "cv.pdf", "carta.pdf", "carta.txt",
        "oferta.json", "seleccion.json", "redaccion.json", "carta.json",
    ):
        assert (carpeta / nombre).exists(), f"Falta {nombre}"
    assert (carpeta / "cv.pdf").read_bytes().startswith(b"%PDF")
    assert (carpeta / "carta.pdf").read_bytes().startswith(b"%PDF")
    assert (carpeta / "carta.txt").read_text(encoding="utf-8") == texto
