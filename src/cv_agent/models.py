from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

# Perfiles de CV posibles. Edita la lista según los que uses.
Perfil = Literal['ia', 'informatica', 'atencion_cliente','mozo_almacén']
NivelHabilidad = Literal["basico", "medio", "avanzado"]
NivelIdioma = Literal['B2','Nativo']

class DatosPersonales(BaseModel):
    nombre: str = Field(min_length=1)
    email: str
    telefono: str | None = None
    ubicacion: str | None = None # Barcelona
    enlaces: list[str] = [] # Github, Linkedin

class Experiencia(BaseModel):
    id: str
    puesto: str = Field(min_length=1)
    empresa: str = Field(min_length=1)
    descripcion: str | None = Field(default=None, min_length=15)
    fecha_inicio: str 
    fecha_fin: str | None = None
    logros: list[str] = Field(default_factory=list) # frases cortas y concretas
    perfiles : list[Perfil] = [] # en que perfiles de CV es relevante

class Formacion(BaseModel):
    id: str
    titulo: str
    centro: str
    fecha_inicio: str
    fecha_fin: str | None = None
    descripcion: str | None = None
    perfiles: list[Perfil] = [] # en que perfiles de CV es relevante

class Proyecto(BaseModel):
    id: str
    nombre: str
    descripcion: str
    tecnologias: list[str] = []
    url: str | None = None
    perfiles: list[Perfil] = [] # en que perfiles de CV es relevante

class Habilidad(BaseModel):
    nombre: str
    nivel: NivelHabilidad
    perfiles: list[Perfil] = []

class Idioma(BaseModel):
    idioma: str
    nivel: str # nativo, B2

class CV(BaseModel):
    datos: DatosPersonales
    resumen: str | None = None
    experiencia: list[Experiencia] = Field(default_factory=list)
    formacion: list[Formacion] = Field(default_factory=list)
    proyectos: list[Proyecto] = Field(default_factory=list)
    habilidades: list[Habilidad] = Field(default_factory=list)
    idiomas: list[Idioma] = Field(default_factory=list)

    @model_validator(mode="after")
    def ids_unicos(self):
        # Ningún id puede repetirse, ni siquiera entre secciones distintas.
        ids = (
            [e.id for e in self.experiencia]
            + [f.id for f in self.formacion]
            + [p.id for p in self.proyectos]
        )
        repetidos = {i for i in ids if ids.count(i) > 1}
        if repetidos:
            raise ValueError(f"ids repetidos en el CV: {repetidos}")
        return self

# Oferta (lo que el modelo extrae del texto)
class Oferta(BaseModel):
    puesto: str | None = None
    empresa: str | None = None
    ubicacion: str | None = None
    fecha_publicacion: date | None = None
    sueldo: str | None = None
    tipo_contrato: str | None = None
    modalidad: str | None = None
    jornada: str | None = None
    horario: str | None = None
    beneficios: list[str] = Field(default_factory=list)
    funciones: list[str] = Field(default_factory=list)
    requisitos_imprescindibles: list[str] = Field(default_factory=list)
    requisitos_deseables: list[str] = Field(default_factory=list)
    tecnologias: list[str] = Field(default_factory=list)
    idiomas: str | None = None
    tono: Literal["formal", "cercano", "tecnico"] | None = None
    palabras_clave: list[str] = Field(default_factory=list)
    url: str | None = None

    @field_validator("fecha_publicacion", mode="before")
    @classmethod
    # Acepta 'DD/MM/AAAA' o 'AAAA-MM-DD' y lo convierte en un objeto date.
    def convertir_fecha(cls, valor):
        if valor is None or isinstance(valor, date):
            return valor
        if isinstance(valor, str):
            valor = valor.strip()
            if valor == "":
                return None
            for formato in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    return datetime.strptime(valor, formato).date()
                except ValueError:
                    continue
        raise ValueError(f"Fecha no reconocida: {valor!r}")

# Partes del CV que se usan (solo ids, no texto)
class Seleccion(BaseModel):
    perfil: Perfil
    ids_experiencia: list[str] = Field(default_factory=list) # en el orden en que denen aparecer
    ids_formacion: list[str] = Field(default_factory=list) # en el orden en que deben aparecer
    ids_proyectos: list[str] = Field(default_factory=list)
    habilidades_destacadas: list[str] = Field(default_factory=list) # nombres de habilidades del cv

# Comprobación contra invenciones
# Lanza ValueError si la selección contiene algo que no existe en el CV maestro
def comprobar_seleccion(seleccion: Seleccion, cv: CV) -> None: 
    problemas = []

    existentes = {
        'experiencia': ({e.id for e in cv.experiencia}, seleccion.ids_experiencia),
        'formacion': ({f.id for f in cv.formacion}, seleccion.ids_formacion),
        'proyectos': ({p.id for p in cv.proyectos}, seleccion.ids_proyectos)
    }
    for seccion, (validos,elegidos) in existentes.items():
        inventados = [i for i in elegidos if i not in validos]
        if inventados:
            problemas.append(f'{seccion}: ids inexistentes {inventados}')

    habilidades_cv = {h.nombre for h in cv.habilidades}

    inventadas = [h for h in seleccion.habilidades_destacadas if h not in habilidades_cv]

    if inventadas:
        problemas.append(f'Habilidades que no están en el CV: {inventadas}')

    if problemas:
        raise ValueError('Selección no válida: ' + '; '.join(problemas))