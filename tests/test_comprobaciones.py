# Tests de las redes de seguridad anti-invención: comprobar_redaccion y comprobar_carta
import pytest

from cv_agent.models import (
    Carta,
    LogrosExperiencia,
    Redaccion,
    Seleccion,
    comprobar_carta,
    comprobar_redaccion,
    numeros,
)


# -----------------------------------
# numeros()
# -----------------------------------

def test_numeros_extrae_cifras_con_decimales():
    assert numeros("Atendí a 200 clientes, 3.500 kg y 2,5 horas") == {"200", "3.500", "2,5"}


def test_numeros_sin_cifras():
    assert numeros("sin cifras aquí") == set()


# -----------------------------------
# comprobar_redaccion
# -----------------------------------

def test_redaccion_valida_pasa(redaccion, cv, seleccion, oferta):
    comprobar_redaccion(redaccion, cv, seleccion, oferta)

# "14" aparece en el logro original de exp2 (Next.js 14)
def test_cifra_que_ya_estaba_en_los_datos_se_acepta(redaccion, cv, seleccion, oferta):
    assert any("14" in logro for logro in redaccion.experiencia[1].logros)
    comprobar_redaccion(redaccion, cv, seleccion, oferta)


def test_ids_de_experiencia_en_otro_orden(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia.reverse()
    with pytest.raises(ValueError, match="deben ser exactamente"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_falta_una_experiencia(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia.pop()
    with pytest.raises(ValueError, match="deben ser exactamente"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_experiencia_inventada(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia.append(LogrosExperiencia(id="exp9", logros=["Algo que no existe"]))
    with pytest.raises(ValueError, match="deben ser exactamente"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_falta_un_proyecto(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.proyectos = []
    with pytest.raises(ValueError, match="proyectos"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_cifra_inventada_en_un_logro(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia[0].logros.append("Atendí a 200 clientes al día")
    with pytest.raises(ValueError, match="cifras"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_cifra_inventada_en_un_proyecto(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.proyectos[0].descripcion += " con una precisión del 95%"
    with pytest.raises(ValueError, match="cifras"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_tecnologia_de_la_oferta_que_no_esta_en_los_datos(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia[0].logros.append("Manejé la carretilla elevadora")
    with pytest.raises(ValueError, match="menciona 'carretilla'"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_mas_de_cuatro_logros(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.experiencia[0].logros = ["a", "b", "c", "d", "e"]
    with pytest.raises(ValueError, match="el máximo es 4"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_experiencia_sin_logros_en_los_datos_debe_quedar_vacia(cv, oferta):
    sel = Seleccion(
        perfil="informatica",
        ids_experiencia=["exp3"],
        ids_formacion=["for1"],
        ids_proyectos=[],
        habilidades_destacadas=[],
    )
    inventa = Redaccion(
        resumen="Técnico en sistemas.",
        experiencia=[LogrosExperiencia(id="exp3", logros=["Administré la web"])],
        proyectos=[],
    )
    with pytest.raises(ValueError, match="debe quedar vacío"):
        comprobar_redaccion(inventa, cv, sel, oferta)

    correcta = Redaccion(
        resumen="Técnico en sistemas.",
        experiencia=[LogrosExperiencia(id="exp3", logros=[])],
        proyectos=[],
    )
    comprobar_redaccion(correcta, cv, sel, oferta)


def test_resumen_con_cifras(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(update={"resumen": "Tengo 10 años de experiencia."})
    with pytest.raises(ValueError, match="el resumen contiene cifras"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_resumen_vacio(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(update={"resumen": "   "})
    with pytest.raises(ValueError, match="el resumen está vacío"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_resumen_con_tecnologia_de_la_oferta_ajena_al_cv(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(update={"resumen": "Manejo de carretilla y atención al público."})
    with pytest.raises(ValueError, match="resumen: menciona 'carretilla'"):
        comprobar_redaccion(r, cv, seleccion, oferta)


def test_redaccion_acumula_todos_los_problemas(redaccion, cv, seleccion, oferta):
    r = redaccion.model_copy(deep=True)
    r.resumen = "Tengo 10 años de experiencia."
    r.experiencia[0].logros.append("Manejé la carretilla")
    r.experiencia.reverse()
    with pytest.raises(ValueError) as error:
        comprobar_redaccion(r, cv, seleccion, oferta)
    mensaje = str(error.value)
    assert "deben ser exactamente" in mensaje
    assert "carretilla" in mensaje
    assert "el resumen contiene cifras" in mensaje


# -----------------------------------
# comprobar_carta
# -----------------------------------

# Copia de la carta con `texto` añadido al párrafo `indice`
def carta_con(carta: Carta, indice: int, texto: str, antes: bool = False) -> Carta:
    parrafos = list(carta.parrafos)
    parrafos[indice] = f"{texto} {parrafos[indice]}" if antes else f"{parrafos[indice]} {texto}"
    return Carta(parrafos=parrafos)


def test_carta_valida_pasa(carta, cv, seleccion, oferta):
    comprobar_carta(carta, cv, seleccion, oferta)


def test_carta_de_cuatro_parrafos_pasa(carta, cv, seleccion, oferta):
    cuatro = Carta(parrafos=[*carta.parrafos[:2], "Un párrafo adicional breve.", carta.parrafos[2]])
    comprobar_carta(cuatro, cv, seleccion, oferta)


def test_carta_con_un_solo_parrafo(carta, cv, seleccion, oferta):
    with pytest.raises(ValueError, match="párrafos"):
        comprobar_carta(Carta(parrafos=[carta.parrafos[0]]), cv, seleccion, oferta)


def test_carta_con_cinco_parrafos(carta, cv, seleccion, oferta):
    cinco = Carta(parrafos=[*carta.parrafos, "Otro.", "Y otro más."])
    with pytest.raises(ValueError, match="párrafos"):
        comprobar_carta(cinco, cv, seleccion, oferta)


def test_carta_con_parrafo_vacio(carta, cv, seleccion, oferta):
    vacia = Carta(parrafos=[carta.parrafos[0], "   ", carta.parrafos[2]])
    with pytest.raises(ValueError, match="párrafos vacíos"):
        comprobar_carta(vacia, cv, seleccion, oferta)


def test_carta_demasiado_larga(cv, seleccion, oferta):
    larga = Carta(parrafos=[" ".join(["palabra"] * 150)] * 3)
    with pytest.raises(ValueError, match="longitud"):
        comprobar_carta(larga, cv, seleccion, oferta)


def test_carta_demasiado_corta(cv, seleccion, oferta):
    corta = Carta(parrafos=["Hola mundo.", "Otro texto.", "Fin."])
    with pytest.raises(ValueError, match="longitud"):
        comprobar_carta(corta, cv, seleccion, oferta)


def test_carta_con_marcadores_entre_corchetes(carta, cv, seleccion, oferta):
    mala = carta_con(carta, 0, "Me llamo [Nombre].")
    with pytest.raises(ValueError, match="corchetes"):
        comprobar_carta(mala, cv, seleccion, oferta)


def test_carta_que_empieza_con_saludo(carta, cv, seleccion, oferta):
    mala = carta_con(carta, 0, "Estimado equipo,", antes=True)
    with pytest.raises(ValueError, match="saludo"):
        comprobar_carta(mala, cv, seleccion, oferta)


def test_carta_que_termina_con_despedida(carta, cv, seleccion, oferta):
    mala = carta_con(carta, -1, "Atentamente.")
    with pytest.raises(ValueError, match="despedida"):
        comprobar_carta(mala, cv, seleccion, oferta)


@pytest.mark.parametrize(
    "frase",
    [
        "Aunque la oferta contempla tareas de almacén, tengo otra experiencia.",
        "No cuento con experiencia en reparto.",
        "Mis habilidades transferibles me ayudarán.",
        "Estimados señores de la empresa.",
        "Si bien la oferta pide carnet, me adaptaré.",
    ],
)
def test_carta_con_carencias_o_expresiones_prohibidas(carta, cv, seleccion, oferta, frase):
    mala = carta_con(carta, 1, frase)
    with pytest.raises(ValueError, match="expresiones prohibidas"):
        comprobar_carta(mala, cv, seleccion, oferta)


def test_carta_con_cifra_inventada(carta, cv, seleccion, oferta):
    mala = carta_con(carta, 1, "Tengo 15 años de experiencia.")
    with pytest.raises(ValueError, match="cifras"):
        comprobar_carta(mala, cv, seleccion, oferta)

# Las fechas que figuran en el CV (09/2025) no cuentan como cifras inventadas
def test_carta_con_fecha_del_cv_se_acepta(carta, cv, seleccion, oferta):
    buena = carta_con(carta, 1, "Trabajé allí desde 09/2025.")
    comprobar_carta(buena, cv, seleccion, oferta)


def test_carta_con_tecnologia_de_la_oferta_que_no_esta_en_los_datos(carta, cv, seleccion, oferta):
    mala = carta_con(carta, 1, "También manejo la carretilla.")
    with pytest.raises(ValueError, match="menciona 'carretilla'"):
        comprobar_carta(mala, cv, seleccion, oferta)


def test_carta_acumula_todos_los_problemas(cv, seleccion, oferta):
    mala = Carta(parrafos=["Estimados señores, me llamo [Nombre] y tengo 15 años."])
    with pytest.raises(ValueError) as error:
        comprobar_carta(mala, cv, seleccion, oferta)
    mensaje = str(error.value)
    for esperado in ("párrafos", "longitud", "corchetes", "saludo", "cifras"):
        assert esperado in mensaje
