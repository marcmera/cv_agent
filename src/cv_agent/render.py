import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from cv_agent.models import CV, Carta, Oferta, Redaccion, Seleccion

CARPETA_TEMPLATES = Path(__file__).parent / "templates"
RAIZ = Path(__file__).resolve().parents[2]
CARPETA_SALIDA = RAIZ / "salida"

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

_entorno = Environment(loader=FileSystemLoader(CARPETA_TEMPLATES), autoescape=True)


# -----------------------------------
# AYUDANTES
# -----------------------------------

# 12 de diciembre de 2026
def fecha_larga(fecha: date) -> str:
    return f"{fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"

# Convierte un texto en un nombre de carpeta seguro
def slug(texto: str, maximo: int = 40) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto[:maximo].strip("_") or "oferta"

# '09/2025 – 06/2026', '2023' o '2024 – Actualidad'
def periodo(inicio: str, fin: str | None) -> str:
    if fin is None:
        return f"{inicio} – Actualidad"
    if fin == inicio:
        return inicio
    return f"{inicio} – {fin}"


def _contacto(cv: CV) -> list[str]:
    d = cv.datos
    return [x for x in [d.ubicacion, d.email, d.telefono, *d.enlaces] if x]


# -----------------------------------
# ENSAMBLAR: hechos del CV maestro + texto escrito por el modelo
# -----------------------------------

# Datos finales del CV listos para la plantilla
def ensamblar_cv(cv: CV, seleccion: Seleccion, redaccion: Redaccion) -> dict:
    exp_cv = {e.id: e for e in cv.experiencia}
    pro_cv = {p.id: p for p in cv.proyectos}
    for_cv = {f.id: f for f in cv.formacion}
    logros = {x.id: x.logros for x in redaccion.experiencia}
    descripciones = {x.id: x.descripcion for x in redaccion.proyectos}

    return {
        "datos": cv.datos,
        "contacto": _contacto(cv),
        "resumen": redaccion.resumen,
        "experiencia": [
            {
                "puesto": exp_cv[i].puesto,
                "empresa": exp_cv[i].empresa,
                "periodo": periodo(exp_cv[i].fecha_inicio, exp_cv[i].fecha_fin),
                "logros": logros.get(i, []),
            }
            for i in seleccion.ids_experiencia
            if i in exp_cv
        ],
        "proyectos": [
            {
                "nombre": pro_cv[i].nombre,
                "descripcion": descripciones.get(i, pro_cv[i].descripcion),
                "tecnologias": pro_cv[i].tecnologias,
                "url": pro_cv[i].url,
            }
            for i in seleccion.ids_proyectos
            if i in pro_cv
        ],
        "formacion": [
            {
                "titulo": for_cv[i].titulo,
                "centro": for_cv[i].centro,
                "periodo": periodo(for_cv[i].fecha_inicio, for_cv[i].fecha_fin),
            }
            for i in seleccion.ids_formacion
            if i in for_cv
        ],
        "habilidades": seleccion.habilidades_destacadas,
        "idiomas": [f"{i.idioma} ({i.nivel})" for i in cv.idiomas],
    }


# -----------------------------------
# HTML -> PDF
# -----------------------------------

def renderizar(plantilla: str, **contexto) -> str:
    return _entorno.get_template(plantilla).render(**contexto)


def _imprimir_pdf(html: str, ruta: Path) -> None:
    from playwright.sync_api import sync_playwright   # import aquí: solo se necesita al generar PDF

    with sync_playwright() as p:
        navegador = p.chromium.launch()
        pagina = navegador.new_page()
        pagina.set_content(html, wait_until="load")
        pagina.pdf(
            path=str(ruta),
            format="A4",
            print_background=True,
            prefer_css_page_size=True,    # márgenes y tamaño los controla el CSS (@page)
        )
        navegador.close()

# Convierte HTML a PDF. Se ejecuta en un hilo aparte porque Jupyter ya tiene un bucle asyncio
def html_a_pdf(html: str, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=1) as ejecutor:
        ejecutor.submit(_imprimir_pdf, html, ruta).result()   # .result() relanza los errores


# -----------------------------------
# FUNCIÓN PRINCIPAL
# -----------------------------------

# Genera cv.pdf y carta.pdf (más los JSON de trazabilidad) y devuelve la carpeta
def generar_documentos(
    cv: CV,
    oferta: Oferta,
    seleccion: Seleccion,
    redaccion: Redaccion,
    carta: Carta,
    texto_carta: str,
    carpeta_base: Path = CARPETA_SALIDA,
) -> Path:
    hoy = date.today()
    carpeta = carpeta_base / (
        f"{hoy:%Y-%m-%d}_{slug(oferta.empresa or 'sin_empresa')}_{slug(oferta.puesto, 30)}"
    )
    carpeta.mkdir(parents=True, exist_ok=True)

    html_cv = renderizar("cv.html", **ensamblar_cv(cv, seleccion, redaccion))
    html_carta = renderizar(
        "carta.html",
        datos=cv.datos,
        contacto=_contacto(cv),
        lugar_fecha=", ".join(x for x in [cv.datos.ubicacion, fecha_larga(hoy)] if x),
        bloques=texto_carta.split("\n\n"),
    )

    html_a_pdf(html_cv, carpeta / "cv.pdf")
    html_a_pdf(html_carta, carpeta / "carta.pdf")

    (carpeta / "carta.txt").write_text(texto_carta, encoding="utf-8")
    for nombre, modelo in [
        ("oferta", oferta),
        ("seleccion", seleccion),
        ("redaccion", redaccion),
        ("carta", carta),
    ]:
        (carpeta / f"{nombre}.json").write_text(modelo.model_dump_json(indent=2), encoding="utf-8")

    return carpeta