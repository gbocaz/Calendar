from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.config import settings

TZ = ZoneInfo(settings.tz)

SMALL_WORDS = {"de", "del", "la", "las", "los", "y", "da", "do", "e"}

CURSOS = [
    "Primer Nivel Transición A",
    "Segundo Nivel Transición A",
    "Segundo Nivel Transición B",
    "1º Básico A",
    "1º Básico B",
    "2º Básico A",
    "2º Básico B",
    "3º Básico A",
    "3º Básico B",
    "4º Básico A",
    "4º Básico B",
    "5º Básico A",
    "5º Básico B",
    "6º Básico A",
    "6º Básico B",
    "7º Básico A",
    "7º Básico B",
    "8º Básico A",
    "8º Básico B",
    "1º Medio A TP",
    "1º Medio B TP",
    "2º Medio A TP",
    "2º Medio B TP",
    "3º Medio A",
    "3º Medio A TP",
    "4º Medio A",
    "4º Medio E TP",
]


def today_chile() -> date:
    return datetime.now(TZ).date()


def parse_fecha(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        # Excel serial date
        try:
            from openpyxl.utils.datetime import from_excel

            return from_excel(value).date()
        except Exception:
            return None
    text = str(value).strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def format_fecha(value: date | None) -> str:
    if not value:
        return ""
    return value.strftime("%d-%m-%Y")


def title_es(name: str) -> str:
    if not name:
        return ""
    parts = name.replace("  ", " ").strip().split()
    out = []
    for i, part in enumerate(parts):
        low = part.lower()
        if i > 0 and low in SMALL_WORDS:
            out.append(low)
        else:
            out.append(part[:1].upper() + part[1:].lower() if part else part)
    return " ".join(out)


def edad(nacimiento: date | None, ref: date | None = None) -> int | None:
    if not nacimiento:
        return None
    ref = ref or today_chile()
    years = ref.year - nacimiento.year
    if (ref.month, ref.day) < (nacimiento.month, nacimiento.day):
        years -= 1
    return years


def cumple_ese_dia(nacimiento: date | None, ref: date) -> bool:
    if not nacimiento:
        return False
    if nacimiento.month == 2 and nacimiento.day == 29:
        try:
            date(ref.year, 2, 29)
            return ref.month == 2 and ref.day == 29
        except ValueError:
            return ref.month == 2 and ref.day == 28
    return nacimiento.month == ref.month and nacimiento.day == ref.day


def proximo_cumple(nacimiento: date | None, ref: date | None = None) -> date | None:
    if not nacimiento:
        return None
    ref = ref or today_chile()
    year = ref.year
    month, day = nacimiento.month, nacimiento.day
    if month == 2 and day == 29:
        try:
            candidate = date(year, 2, 29)
        except ValueError:
            candidate = date(year, 2, 28)
    else:
        candidate = date(year, month, day)
    if candidate < ref:
        year += 1
        if month == 2 and day == 29:
            try:
                candidate = date(year, 2, 29)
            except ValueError:
                candidate = date(year, 2, 28)
        else:
            candidate = date(year, month, day)
    return candidate


def dias_para(nacimiento: date | None, ref: date | None = None) -> int | None:
    nxt = proximo_cumple(nacimiento, ref)
    if not nxt:
        return None
    ref = ref or today_chile()
    return (nxt - ref).days


def mes_dia_key(nacimiento: date | None) -> tuple[int, int]:
    if not nacimiento:
        return (99, 99)
    return (nacimiento.month, nacimiento.day)
