#Fixtures compartidas por todos los tests.

# Usan datos FICTICIOS (Ana Prueba), para que los tests sean reproducibles y no dependan de lo que tengas en data/cv_maestro.json.

import copy
import pytest

from cv_agent.models import (
    CV,
    Carta,
    DescripcionProyecto,
    LogrosExperiencia,
    Oferta,
    Redaccion,
    Seleccion,
)

DATOS_CV = {
    "datos": {
        "nombre": "Ana Prueba",
        "email": "ana@ejemplo.com",
        "telefono": "+34 600 000 000",
        "ubicacion": "Barcelona",
        "enlaces": ["GitHub: anaprueba"],
    },
    "resumen": None,
    "experiencia": [
        {
            "id": "exp1",
            "puesto": "Dependiente",
            "empresa": "Tienda Ejemplo",
            "fecha_inicio": "09/2025",
            "fecha_fin": "06/2026",
            "logros": [
                "Atendí a clientes en mostrador",
                "Abrí y cerré el local",
                "Controlé el stock",
            ],
            "perfiles": ["atencion_cliente"],
        },
        {
            "id": "exp2",
            "puesto": "Prácticas de desarrollo web",
            "empresa": "Hospital Ejemplo",
            "fecha_inicio": "09/2023",
            "fecha_fin": "11/2023",
            "logros": ["Desarrollé un CRM web con Next.js 14"],
            "perfiles": ["informatica"],
        },
        {
            "id": "exp3",
            "puesto": "Prácticas de administración web",
            "empresa": "Universidad Ejemplo",
            "fecha_inicio": "09/2023",
            "fecha_fin": "09/2023",
            "logros": [],
            "perfiles": ["informatica"],
        },
    ],
    "formacion": [
        {
            "id": "for1",
            "titulo": "Técnico en Sistemas Microinformáticos y Redes",
            "centro": "Instituto Ejemplo",
            "fecha_inicio": "2020",
            "fecha_fin": "2022",
            "descripcion": None,
            "perfiles": ["informatica"],
        },
        {
            "id": "for2",
            "titulo": "Grado en Ciencia de Datos Aplicada",
            "centro": "Universidad Ejemplo",
            "fecha_inicio": "2024",
            "fecha_fin": None,
            "descripcion": None,
            "perfiles": ["ia"],
        },
    ],
    "proyectos": [
        {
            "id": "pro1",
            "nombre": "Clasificador de ejemplo",
            "descripcion": "Modelo de clasificación entrenado con scikit-learn",
            "tecnologias": ["Python", "scikit-learn"],
            "url": None,
            "perfiles": ["ia"],
        }
    ],
    "habilidades": [
        {"nombre": "Python", "nivel": "medio", "perfiles": ["ia"]},
        {"nombre": "Atención al cliente", "nivel": "medio", "perfiles": ["atencion_cliente"]},
        {"nombre": "Excel", "nivel": "medio", "perfiles": []},
    ],
    "idiomas": [
        {"idioma": "Castellano", "nivel": "Nativo"},
        {"idioma": "Inglés", "nivel": "B2"},
    ],
}

TEXTO_OFERTA = """
Empleos
Mis ofertas
Mozo/a de almacén
EMPRESA EJEMPLO
Barcelona
Presencial
1.500€ - 1.500€ Bruto/mes
Contrato indefinido, jornada intensiva - mañana
Publicada Hace 3h

Ana Prueba
70% compatible
Conocimientos necesarios que no tienes
Carretilla elevadora

Descripción
En Empresa Ejemplo S.L. buscamos un/a mozo/a de almacén para nuestro centro de Barcelona.

Funciones principales
Preparación y expedición de pedidos.
Carga y descarga de mercancías.
Manejo de carretilla.

Requisitos
Permiso de conducir B en vigor.
Experiencia en preparación de pedidos.
Se valorará positivamente:
Carnet de carretillero.

Ofertas similares
Mozo almacén con carnet de conducir - Otra Empresa
Contrato de 3 meses
2000 € - 2300 € Bruto/mes
"""

TEXTO_OFERTA_DATOS = """
Analista de datos junior
DATOS EJEMPLO S.L.
Barcelona - Híbrido
Publicada Hace 2d

Buscamos una persona para unirse a nuestro equipo de datos.

Funciones
Limpieza y análisis de datos con Python y SQL.
Creación de cuadros de mando con Power BI.
Entrenamiento de modelos de clasificación con scikit-learn.

Requisitos
Conocimientos de Python y SQL.
Formación en ciencia de datos o similar.
Se valorará: experiencia con Power BI.
"""

# Sustituye a llamar_modelo: devuelve respuestas preparadas y guarda las llamadas
class LLMFalso:

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def __call__(self, sistema, usuario, **kwargs):
        self.llamadas.append({"sistema": sistema, "usuario": usuario, **kwargs})
        if not self.respuestas:
            raise AssertionError("El modelo falso se quedó sin respuestas preparadas")
        return self.respuestas.pop(0)

# Instala un modelo falso en el pipeline: llm = llm_falso([resp1, resp2, ...])
@pytest.fixture
def llm_falso(monkeypatch):

    def instalar(respuestas):
        falso = LLMFalso(respuestas)
        monkeypatch.setattr("cv_agent.pipeline.llamar_modelo", falso)
        return falso

    return instalar


@pytest.fixture
def datos_cv():
    return copy.deepcopy(DATOS_CV)


@pytest.fixture
def cv(datos_cv):
    return CV.model_validate(datos_cv)


@pytest.fixture
def texto_oferta():
    return TEXTO_OFERTA


@pytest.fixture
def texto_oferta_datos():
    return TEXTO_OFERTA_DATOS


@pytest.fixture
def oferta():
    return Oferta(
        puesto="Mozo/a de almacén",
        empresa="Empresa Ejemplo S.L.",
        ubicacion="Barcelona",
        sueldo="1.500€ Bruto/mes",
        funciones=["Preparación de pedidos", "Carga y descarga de mercancías"],
        requisitos_imprescindibles=[
            "Permiso de conducir B",
            "Experiencia en preparación de pedidos",
        ],
        requisitos_deseables=["Carnet de carretillero"],
        tecnologias=["carretilla", "furgoneta"],
        tono="formal",
        palabras_clave=["almacén", "reparto"],
    )


@pytest.fixture
def seleccion():
    return Seleccion(
        perfil="atencion_cliente",
        ids_experiencia=["exp1", "exp2"],
        ids_formacion=["for1"],
        ids_proyectos=["pro1"],
        habilidades_destacadas=["Atención al cliente", "Python"],
    )


@pytest.fixture
def redaccion():
    return Redaccion(
        resumen="Técnico en sistemas microinformáticos con experiencia atendiendo al público.",
        experiencia=[
            LogrosExperiencia(
                id="exp1",
                logros=["Atendí a clientes en mostrador", "Abrí y cerré el local"],
            ),
            LogrosExperiencia(id="exp2", logros=["Desarrollé un CRM web con Next.js 14"]),
        ],
        proyectos=[
            DescripcionProyecto(
                id="pro1",
                descripcion="Modelo de clasificación entrenado con scikit-learn",
            )
        ],
    )


@pytest.fixture
def carta():
    return Carta(
        parrafos=[
            "Me dirijo a su equipo para presentar mi candidatura al puesto de mozo/a de almacén "
            "en Empresa Ejemplo S.L. Me interesa la preparación de pedidos y la organización del "
            "almacén que describe la oferta. Soy técnico en sistemas microinformáticos y he "
            "trabajado como dependiente.",
            "En mi puesto como dependiente atendí a clientes en mostrador, abrí y cerré el local "
            "y controlé el stock. Son tareas de organización y de trato directo que se relacionan "
            "con la recepción y colocación de productos que su empresa necesita. Mi formación "
            "técnica me ha dado una base sólida para aprender con rapidez el manejo de los equipos "
            "y los procedimientos del almacén. Además, he trabajado en equipo organizando las "
            "tareas diarias.",
            "Agradezco su atención y quedo a su disposición para ampliar cualquier información "
            "en una entrevista.",
        ]
    )