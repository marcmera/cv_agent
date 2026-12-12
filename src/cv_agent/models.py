import re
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

# ----------------------------------- 
# REDACCIÓN: textos que escribe el modelo (los hechos los pone el código)
# -----------------------------------

class LogrosExperiencia(BaseModel):
    id: str
    logros: list[str] = []


class DescripcionProyecto(BaseModel):
    id: str
    descripcion: str


class Redaccion(BaseModel):
    resumen: str
    experiencia: list[LogrosExperiencia] = []
    proyectos: list[DescripcionProyecto] = []


# ----------------------------------- 
# COMPROBACIÓN DE LA REDACCIÓN: red de seguridad contra invenciones
# -----------------------------------

MAX_LOGROS_POR_EXPERIENCIA = 4

# Todos los números que aparecen en un texto (por ejemplo '3.500', '40', '2023')
def numeros(texto: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", texto))

# True si `palabra` aparece en `texto` como palabra completa, sin distinguir mayúsculas
def _contiene(texto: str, palabra: str) -> bool:
    patron = rf"(?<!\w){re.escape(palabra.lower())}(?!\w)"
    return re.search(patron, texto.lower()) is not None

# Compara un texto nuevo con los datos originales de los que debe salir
def _problemas_texto(etiqueta: str, base: str, nuevo: str, tecnologias_oferta: list[str]) -> list[str]:
    problemas = []

    inventados = numeros(nuevo) - numeros(base)
    if inventados:
        problemas.append(f"{etiqueta}: cifras que no están en los datos {sorted(inventados)}")

    for tecnologia in tecnologias_oferta:
        if _contiene(nuevo, tecnologia) and not _contiene(base, tecnologia):
            problemas.append(
                f"{etiqueta}: menciona '{tecnologia}', que no figura en los datos de ese elemento"
            )
    return problemas

# Lanza ValueError si la redacción contiene algo que no está en el CV maestro
def comprobar_redaccion(redaccion: Redaccion, cv: CV, seleccion: Seleccion, oferta: Oferta) -> None:
    problemas = []
    tecnologias_oferta = [t for t in oferta.tecnologias if t.strip()]

    exp_cv = {e.id: e for e in cv.experiencia}
    pro_cv = {p.id: p for p in cv.proyectos}
    for_cv = {f.id: f for f in cv.formacion}

    # 1. Ids: mismos elementos y mismo orden que en la selección
    ids_exp = [e.id for e in redaccion.experiencia]
    if ids_exp != seleccion.ids_experiencia:
        problemas.append(
            f"los ids de experiencia {ids_exp} deben ser exactamente {seleccion.ids_experiencia}, en ese orden"
        )
    ids_pro = [p.id for p in redaccion.proyectos]
    if ids_pro != seleccion.ids_proyectos:
        problemas.append(
            f"los ids de proyectos {ids_pro} deben ser exactamente {seleccion.ids_proyectos}, en ese orden"
        )

    # 2. Experiencias: cifras, tecnologías y límites
    for item in redaccion.experiencia:
        original = exp_cv.get(item.id)
        if original is None:
            continue    # el id inexistente ya se ha señalado arriba
        if len(item.logros) > MAX_LOGROS_POR_EXPERIENCIA:
            problemas.append(
                f"{item.id}: {len(item.logros)} logros, el máximo es {MAX_LOGROS_POR_EXPERIENCIA}"
            )
        if not original.logros and item.logros:
            problemas.append(f"{item.id}: no tiene logros en los datos, debe quedar vacío")
        problemas += _problemas_texto(
            item.id, " ".join(original.logros), " ".join(item.logros), tecnologias_oferta
        )

    # 3. Proyectos: cifras y tecnologías
    for item in redaccion.proyectos:
        original = pro_cv.get(item.id)
        if original is None:
            continue
        base = f"{original.descripcion} {' '.join(original.tecnologias)}"
        problemas += _problemas_texto(item.id, base, item.descripcion, tecnologias_oferta)

    # 4. Resumen: no vacío, sin cifras y sin tecnologías ajenas al CV seleccionado
    if not redaccion.resumen.strip():
        problemas.append("el resumen está vacío")
    if re.search(r"\d", redaccion.resumen):
        problemas.append("el resumen contiene cifras y no debe tenerlas")

    base_resumen = " ".join(
        [
            *(" ".join(exp_cv[i].logros) for i in seleccion.ids_experiencia if i in exp_cv),
            *(
                f"{pro_cv[i].descripcion} {' '.join(pro_cv[i].tecnologias)}"
                for i in seleccion.ids_proyectos
                if i in pro_cv
            ),
            *(f"{for_cv[i].titulo} {for_cv[i].centro}" for i in seleccion.ids_formacion if i in for_cv),
            *seleccion.habilidades_destacadas,
        ]
    )
    for tecnologia in tecnologias_oferta:
        if _contiene(redaccion.resumen, tecnologia) and not _contiene(base_resumen, tecnologia):
            problemas.append(f"resumen: menciona '{tecnologia}', que no figura en los datos seleccionados")

    if problemas:
        raise ValueError("Redacción no válida: " + "; ".join(problemas))

# ----------------------------------- 
# CARTA DE PRESENTACIÓN
# -----------------------------------

MIN_PALABRAS_CARTA = 90
MAX_PALABRAS_CARTA = 330
DESPEDIDAS = r"(?i)\b(atentamente|cordialmente|un saludo|saludos cordiales|reciban un cordial)\b"
SALUDOS = ("estimad", "hola", "buenos", "buenas", "apreciad", "distinguid")
FRASES_PROHIBIDAS = (
    r"(?i)(aunque la oferta|si bien la oferta|a pesar de que la oferta|no cuento con|"
    r"no tengo experiencia|carezco de|transferibles|señores)"
)


class Carta(BaseModel):
    parrafos: list[str]

# Texto del que la carta puede sacar hechos: lo seleccionado del CV y el puesto/empresa de la oferta
def _texto_base_carta(cv: CV, seleccion: Seleccion, oferta: Oferta) -> str:
    exp_cv = {e.id: e for e in cv.experiencia}
    pro_cv = {p.id: p for p in cv.proyectos}
    for_cv = {f.id: f for f in cv.formacion}
    return " ".join(
        [
            *(
                f"{exp_cv[i].puesto} {exp_cv[i].empresa} {exp_cv[i].fecha_inicio} "
                f"{exp_cv[i].fecha_fin or ''} {' '.join(exp_cv[i].logros)}"
                for i in seleccion.ids_experiencia
                if i in exp_cv
            ),
            *(
                f"{pro_cv[i].nombre} {pro_cv[i].descripcion} {' '.join(pro_cv[i].tecnologias)}"
                for i in seleccion.ids_proyectos
                if i in pro_cv
            ),
            *(
                f"{for_cv[i].titulo} {for_cv[i].centro} {for_cv[i].fecha_inicio} {for_cv[i].fecha_fin or ''}"
                for i in seleccion.ids_formacion
                if i in for_cv
            ),
            *seleccion.habilidades_destacadas,
            oferta.puesto,
            oferta.empresa or "",
        ]
    )

# Lanza ValueError si la carta contiene algo que no está en el CV o rompe el formato
def comprobar_carta(carta: Carta, cv: CV, seleccion: Seleccion, oferta: Oferta) -> None:
    problemas = []
    parrafos = [p.strip() for p in carta.parrafos]
    texto = " ".join(parrafos)
    tecnologias_oferta = [t for t in oferta.tecnologias if t.strip()]

    # 1. Estructura
    if not 3 <= len(parrafos) <= 4:
        problemas.append(f"tiene {len(parrafos)} párrafos, debe tener 3 (o 4 como máximo)")
    if any(not p for p in parrafos):
        problemas.append("hay párrafos vacíos")

    # 2. Longitud
    palabras = len(texto.split())
    if not MIN_PALABRAS_CARTA <= palabras <= MAX_PALABRAS_CARTA:
        problemas.append(
            f"longitud de {palabras} palabras, debe estar entre 150 y 280 "
            "(o menos si los datos no dan para más, pero nunca menos de 100)"
        )

    # 3. Marcadores sin rellenar
    if re.search(r"[\[\]]", texto):
        problemas.append("contiene marcadores entre corchetes; no uses [Empresa] ni similares")

    # 4. Saludo y despedida: los añade el programa
    if parrafos and parrafos[0].lower().startswith(SALUDOS):
        problemas.append("el primer párrafo empieza con un saludo; el saludo lo añade el programa")
    if parrafos and re.search(DESPEDIDAS, parrafos[-1]):
        problemas.append("el último párrafo incluye una despedida; la añade el programa")

    # 5. Carencias, disculpas y expresiones prohibidas
    if re.search(FRASES_PROHIBIDAS, texto):
        problemas.append(
            "menciona carencias o usa expresiones prohibidas ('aunque la oferta...', "
            "'no cuento con', 'transferibles', 'señores'); céntrate solo en lo que sí aporta "
            "y usa 'su equipo' o 'su empresa'"
        )

    # 6. Cifras y tecnologías que no estén en los datos
    problemas += _problemas_texto(
        "carta", _texto_base_carta(cv, seleccion, oferta), texto, tecnologias_oferta
    )

    if problemas:
        raise ValueError("Carta no válida: " + "; ".join(problemas))