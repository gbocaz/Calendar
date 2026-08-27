from __future__ import annotations

from datetime import date, timedelta

from icalendar import Calendar, Event, vText

from app.config import settings
from app.dates import format_fecha, title_es


def _uid(kind: str, local_id: int) -> str:
    return f"maryward-{kind}-{local_id}@colegiomaryward.cl"


def _event(kind: str, person: dict) -> Event | None:
    nacimiento: date | None = person.get("fecha_nacimiento")
    if not nacimiento:
        return None
    event = Event()
    nombre = person["nombre"] if kind == "alumno" else title_es(person["nombre"])
    if kind == "alumno":
        summary = f"🎂 Cumpleaños alumno: {nombre}"
        description = (
            f"{nombre}\nCurso: {person.get('curso')}\n"
            f"Nacimiento: {format_fecha(nacimiento)}\n"
            f"Colegio Bicentenario Mary Ward"
        )
        cal_name = "Cumpleaños Alumnos Mary Ward"
    else:
        tipo = (person.get("tipo") or "").title()
        summary = f"🎂 Cumpleaños colaborador: {nombre}"
        description = (
            f"{nombre}\n{tipo}\nRUT: {person.get('rut')}\n"
            f"Nacimiento: {format_fecha(nacimiento)}\n"
            f"Colegio Bicentenario Mary Ward"
        )
        cal_name = "Cumpleaños Colaboradores Mary Ward"
    event.add("summary", summary)
    event.add("description", description)
    event.add("dtstart", nacimiento)
    event.add("dtend", nacimiento + timedelta(days=1))
    event.add("rrule", {"freq": "yearly"})
    event.add("uid", _uid(kind, person["id"]))
    event.add("transp", "TRANSPARENT")
    event.add("categories", ["CUMPLEAÑOS", kind.upper()])
    event["X-MARYWARD-KIND"] = vText(kind)
    event["X-MARYWARD-ID"] = vText(str(person["id"]))
    event["X-WR-CALNAME"] = vText(cal_name)
    return event


def build_ics(alumnos: list[dict], colaboradores: list[dict]) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//Colegio Bicentenario Mary Ward//Cumpleaños//ES")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", "Cumpleaños Mary Ward")
    cal.add("x-wr-timezone", settings.tz)
    for person in alumnos:
        if person.get("en_calendario") is False:
            continue
        event = _event("alumno", person)
        if event:
            cal.add_component(event)
    for person in colaboradores:
        if person.get("en_calendario") is False:
            continue
        event = _event("colaborador", person)
        if event:
            cal.add_component(event)
    return cal.to_ical()


def event_body(kind: str, person: dict) -> dict | None:
    nacimiento: date | None = person.get("fecha_nacimiento")
    if not nacimiento:
        return None
    nombre = person["nombre"] if kind == "alumno" else title_es(person["nombre"])
    if kind == "alumno":
        summary = f"🎂 Cumpleaños alumno: {nombre}"
        description = f"{nombre}\nCurso: {person.get('curso')}\nNacimiento: {format_fecha(nacimiento)}"
        color = "7"
    else:
        summary = f"🎂 Cumpleaños colaborador: {nombre}"
        description = (
            f"{nombre}\n{(person.get('tipo') or '').title()}\n"
            f"RUT: {person.get('rut')}\nNacimiento: {format_fecha(nacimiento)}"
        )
        color = "4"
    start = nacimiento.isoformat()
    end = (nacimiento + timedelta(days=1)).isoformat()
    return {
        "summary": summary,
        "description": description,
        "colorId": color,
        "start": {"date": start},
        "end": {"date": end},
        "recurrence": ["RRULE:FREQ=YEARLY"],
        "transparency": "transparent",
        "extendedProperties": {
            "private": {
                "maryward_kind": kind,
                "maryward_id": str(person["id"]),
            }
        },
    }
