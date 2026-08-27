from datetime import date

from app.dates import cumple_ese_dia, parse_fecha, proximo_cumple, title_es
from app.io_files import parse_alumnos_text, parse_colaboradores_text
from app.icsutil import build_ics
from app.mailer import render_email


def test_parse_fecha_chilena():
    assert parse_fecha("8-08-1996") == date(1996, 8, 8)
    assert parse_fecha("27-08-1970") == date(1970, 8, 27)
    assert parse_fecha("2020-01-02") == date(2020, 1, 2)


def test_cumple_ese_dia_y_bisiesto():
    assert cumple_ese_dia(date(2008, 8, 27), date(2026, 8, 27))
    assert not cumple_ese_dia(date(2008, 8, 26), date(2026, 8, 27))
    assert cumple_ese_dia(date(2012, 2, 29), date(2024, 2, 29))
    assert cumple_ese_dia(date(2012, 2, 29), date(2026, 2, 28))
    assert not cumple_ese_dia(date(2012, 2, 29), date(2026, 2, 27))


def test_proximo_cumple_cruza_ano():
    assert proximo_cumple(date(2010, 1, 5), date(2026, 8, 27)) == date(2027, 1, 5)
    assert proximo_cumple(date(2010, 8, 27), date(2026, 8, 27)) == date(2026, 8, 27)


def test_title_es():
    assert title_es("MARIA CECILIA CAMPOS CAMPOS") == "Maria Cecilia Campos Campos"
    assert "de las" in title_es("ALICIA DE LAS MERCEDES CANDIA SOLIS")


def test_parse_alumnos_y_colaboradores_texto():
    alumnos = parse_alumnos_text(
        "David Eduardo Pastén Sepúlveda 4º Medio A 27-08-2008\n"
        "Maria Cecilia Campos Campos Primer Nivel Transición A 01-01-2020\n"
    )
    assert len(alumnos) == 2
    assert alumnos[0]["curso"] == "4º Medio A"
    colabs = parse_colaboradores_text(
        "10.259.196-8 MARIA CECILIA CAMPOS CAMPOS ASISTENTE 27-08-1970 ACTIVO\n"
        "18.216.836-K DANIELA VERONICA CASTRO NAVARRETE DOCENTE ACTIVO\n"
    )
    assert colabs[0]["tipo"] == "ASISTENTE"
    assert colabs[1]["fecha_nacimiento"] is None


def test_ics_y_correo():
    ics = build_ics(
        [{"id": 1, "nombre": "Ana", "curso": "1º Básico A", "fecha_nacimiento": date(2019, 3, 15), "en_calendario": True}],
        [{"id": 2, "nombre": "PEDRO SOTO", "tipo": "DOCENTE", "rut": "1-9", "fecha_nacimiento": date(1980, 8, 27), "en_calendario": True}],
    )
    text = ics.decode()
    assert "Cumpleaños alumno: Ana" in text
    assert "RRULE" in text
    subject, html, plain = render_email(
        {
            "fecha": date(2026, 8, 27),
            "alumnos": [{"nombre": "David Eduardo Pastén Sepúlveda", "curso": "4º Medio A", "fecha": "27-08-2008", "edad": 18}],
            "colaboradores": [{"nombre": "Maria Cecilia Campos Campos", "tipo": "Asistente", "fecha": "27-08-1970", "edad": 56}],
        }
    )
    assert "4º Medio A" in html
    assert "Maria Cecilia Campos Campos" in html
    assert "Cumpleaños de hoy" in subject
    assert "COLABORADORES" in plain
