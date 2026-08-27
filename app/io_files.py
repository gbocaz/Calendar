from __future__ import annotations

import io
import re
from datetime import date

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pypdf import PdfReader

from app.dates import CURSOS, format_fecha, mes_dia_key, parse_fecha, title_es

HEADER_FILL = PatternFill("solid", fgColor="6B1D36")
HEADER_FONT = Font(color="FFFFFF", bold=True, name="Calibri")
ALT_FILL = PatternFill("solid", fgColor="F7EDE8")


def _style_header(ws) -> None:
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[letter].width = min(max(width + 4, 14), 42)


def alumnos_workbook(rows: list[dict]) -> bytes:
    ordered = sorted(
        rows,
        key=lambda r: (*mes_dia_key(r.get("fecha_nacimiento")), r.get("nombre") or ""),
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "Alumnos"
    ws.append(
        [
            "Nombre",
            "Curso",
            "Fecha nacimiento",
            "Mes",
            "Día",
            "En calendario",
        ]
    )
    for r in ordered:
        fecha: date | None = r.get("fecha_nacimiento")
        ws.append(
            [
                r.get("nombre"),
                r.get("curso"),
                format_fecha(fecha),
                fecha.month if fecha else "",
                fecha.day if fecha else "",
                "Sí" if r.get("en_calendario") else "No",
            ]
        )
    _style_header(ws)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def colaboradores_workbook(rows: list[dict]) -> bytes:
    ordered = sorted(
        rows,
        key=lambda r: (*mes_dia_key(r.get("fecha_nacimiento")), r.get("nombre") or ""),
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "Colaboradores"
    ws.append(
        [
            "RUT",
            "Nombre",
            "Tipo",
            "Fecha nacimiento",
            "Mes",
            "Día",
            "Estado",
            "En calendario",
        ]
    )
    for r in ordered:
        fecha: date | None = r.get("fecha_nacimiento")
        ws.append(
            [
                r.get("rut"),
                title_es(r.get("nombre") or ""),
                r.get("tipo"),
                format_fecha(fecha),
                fecha.month if fecha else "",
                fecha.day if fecha else "",
                r.get("estado") or "ACTIVO",
                "Sí" if r.get("en_calendario") else "No",
            ]
        )
    _style_header(ws)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def plantilla_alumnos() -> bytes:
    return alumnos_workbook(
        [
            {
                "nombre": "Ejemplo Estudiante Pérez",
                "curso": "1º Básico A",
                "fecha_nacimiento": date(2019, 3, 15),
                "en_calendario": True,
            }
        ]
    )


def plantilla_colaboradores() -> bytes:
    return colaboradores_workbook(
        [
            {
                "rut": "12.345.678-9",
                "nombre": "Ejemplo Docente Soto",
                "tipo": "DOCENTE",
                "fecha_nacimiento": date(1985, 6, 20),
                "estado": "ACTIVO",
                "en_calendario": True,
            }
        ]
    )


def _cell(row, *names) -> str:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return str(row[name]).strip()
    return ""


def _norm_header(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def _sheet_dicts(content: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [_norm_header(str(h or "")) for h in rows[0]]
    out = []
    for raw in rows[1:]:
        if not any(raw):
            continue
        item = {headers[i]: raw[i] for i in range(min(len(headers), len(raw)))}
        out.append(item)
    return out


def parse_alumnos_excel(content: bytes) -> list[dict]:
    items = []
    for row in _sheet_dicts(content):
        nombre = _cell(row, "nombre", "nombres estudiante", "nombre completo")
        if not nombre:
            nombres = _cell(row, "nombres", "nombres estudiante")
            ap = _cell(row, "apellido paterno", "apellido paterno estudiante")
            am = _cell(row, "apellido materno", "apellido materno estudiante")
            nombre = " ".join(p for p in [nombres, ap, am] if p).strip()
        curso = _cell(row, "curso", "curso estudiante")
        fecha = parse_fecha(
            row.get("fecha nacimiento")
            or row.get("fecha de nacimiento")
            or row.get("fecha de nacimiento estudiante")
            or row.get("nacimiento")
        )
        if not nombre:
            continue
        cal = _cell(row, "en calendario").lower()
        en_cal = cal not in {"no", "0", "false", "n"}
        items.append(
            {
                "nombre": nombre,
                "curso": curso,
                "fecha_nacimiento": fecha,
                "en_calendario": en_cal if cal else bool(fecha),
            }
        )
    return items


def parse_colaboradores_excel(content: bytes) -> list[dict]:
    items = []
    for row in _sheet_dicts(content):
        rut = _cell(row, "rut")
        nombre = _cell(row, "nombre", "nombre completo")
        tipo = (_cell(row, "tipo", "tipo contrato") or "DOCENTE").upper()
        if "ASIST" in tipo:
            tipo = "ASISTENTE"
        else:
            tipo = "DOCENTE"
        fecha = parse_fecha(
            row.get("fecha nacimiento")
            or row.get("fecha de nacimiento")
            or row.get("nacimiento")
        )
        estado = (_cell(row, "estado") or "ACTIVO").upper()
        if not rut or not nombre:
            continue
        cal = _cell(row, "en calendario").lower()
        items.append(
            {
                "rut": rut,
                "nombre": nombre,
                "tipo": tipo,
                "fecha_nacimiento": fecha,
                "estado": estado,
                "en_calendario": cal not in {"no", "0", "false", "n"} if cal else bool(fecha),
            }
        )
    return items


def parse_alumnos_pdf(content: bytes) -> list[dict]:
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return parse_alumnos_text(text)


def parse_alumnos_text(text: str) -> list[dict]:
    courses = sorted(CURSOS, key=len, reverse=True)
    date_re = re.compile(r"(\d{1,2}-\d{2}-\d{4})$")
    items = []
    for raw in text.splitlines():
        line = raw.strip()
        match = date_re.search(line)
        if not match:
            continue
        rest = line[: match.start()].strip()
        curso = None
        nombre = None
        for course in courses:
            if rest.endswith(course):
                curso = course
                nombre = rest[: -len(course)].strip()
                break
        if not curso or not nombre:
            continue
        items.append(
            {
                "nombre": nombre,
                "curso": curso,
                "fecha_nacimiento": parse_fecha(match.group(1)),
                "en_calendario": True,
            }
        )
    return items


def parse_colaboradores_pdf(content: bytes) -> list[dict]:
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return parse_colaboradores_text(text)


def parse_colaboradores_text(text: str) -> list[dict]:
    rut_re = re.compile(r"^(\d{1,2}\.\d{3}\.\d{3}-[\dkK])\s+(.+)$")
    items = []
    for raw in text.splitlines():
        line = raw.strip()
        match = rut_re.match(line)
        if not match:
            continue
        rut, rest = match.group(1), match.group(2)
        tipo_m = re.search(r"\b(DOCENTE|ASISTENTE)\b", rest)
        if not tipo_m:
            continue
        nombre = rest[: tipo_m.start()].strip()
        after = rest[tipo_m.end() :].strip()
        fecha_m = re.search(r"(\d{1,2}-\d{2}-\d{4})", after)
        fecha = parse_fecha(fecha_m.group(1)) if fecha_m else None
        items.append(
            {
                "rut": rut,
                "nombre": nombre,
                "tipo": tipo_m.group(1),
                "fecha_nacimiento": fecha,
                "estado": "ACTIVO" if "ACTIVO" in after else "ACTIVO",
                "en_calendario": bool(fecha),
            }
        )
    return items
