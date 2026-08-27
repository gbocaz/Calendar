from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import DATA_DIR
from app.dates import parse_fecha
from app.models import Alumno, Colaborador, Setting


def seed_if_empty(db: Session) -> dict:
    alumnos_n = db.query(Alumno).count()
    colab_n = db.query(Colaborador).count()
    if alumnos_n or colab_n:
        return {"skipped": True, "alumnos": alumnos_n, "colaboradores": colab_n}

    alumnos_path = DATA_DIR / "alumnos.json"
    colab_path = DATA_DIR / "colaboradores.json"
    alumnos = json.loads(alumnos_path.read_text(encoding="utf-8"))
    colaboradores = json.loads(colab_path.read_text(encoding="utf-8"))

    for row in alumnos:
        fecha = parse_fecha(row.get("fecha_nacimiento"))
        db.add(
            Alumno(
                nombre=row["nombre"].strip(),
                curso=row["curso"].strip(),
                fecha_nacimiento=fecha,
                en_calendario=bool(fecha),
            )
        )
    for row in colaboradores:
        fecha = parse_fecha(row.get("fecha_nacimiento"))
        db.add(
            Colaborador(
                rut=row["rut"].strip(),
                nombre=row["nombre"].strip(),
                tipo=row["tipo"].strip().upper(),
                fecha_nacimiento=fecha,
                estado=row.get("estado") or "ACTIVO",
                en_calendario=bool(fecha),
            )
        )
    if not db.get(Setting, "notify_email"):
        db.add(Setting(key="notify_email", value=""))
    if not db.get(Setting, "daily_email_enabled"):
        db.add(Setting(key="daily_email_enabled", value="1"))
    db.commit()
    return {
        "skipped": False,
        "alumnos": len(alumnos),
        "colaboradores": len(colaboradores),
    }


def load_json_lists(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))
