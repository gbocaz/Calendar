from __future__ import annotations

import json
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.config import settings
from app.icsutil import event_body
from app.models import Activity, Alumno, Colaborador, Setting

SCOPES = ["https://www.googleapis.com/auth/calendar"]
CAL_ALUMNOS = "Cumpleaños Alumnos — Mary Ward"
CAL_COLABS = "Cumpleaños Colaboradores — Mary Ward"


class GoogleNotConfigured(RuntimeError):
    pass


def google_ready() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def has_token() -> bool:
    return settings.google_token_path.exists()


def _client_config() -> dict:
    return {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.google_redirect_uri],
        }
    }


def authorization_url() -> str:
    if not google_ready():
        raise GoogleNotConfigured("Faltan GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET")
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES)
    flow.redirect_uri = settings.google_redirect_uri
    url, _state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return url


def exchange_code(code: str) -> None:
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES)
    flow.redirect_uri = settings.google_redirect_uri
    flow.fetch_token(code=code)
    _save_creds(flow.credentials)


def _save_creds(creds: Credentials) -> None:
    settings.google_token_path.parent.mkdir(parents=True, exist_ok=True)
    settings.google_token_path.write_text(creds.to_json(), encoding="utf-8")


def load_creds() -> Credentials | None:
    path: Path = settings.google_token_path
    if not path.exists():
        return None
    creds = Credentials.from_authorized_user_info(json.loads(path.read_text()), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_creds(creds)
    return creds


def disconnect() -> None:
    if settings.google_token_path.exists():
        settings.google_token_path.unlink()


def _service():
    creds = load_creds()
    if not creds:
        raise GoogleNotConfigured("Google Calendar no está conectado")
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def _get_setting(db: Session, key: str) -> str:
    row = db.get(Setting, key)
    return row.value if row else ""


def _set_setting(db: Session, key: str, value: str) -> None:
    row = db.get(Setting, key)
    if row:
        row.value = value
    else:
        db.add(Setting(key=key, value=value))


def ensure_calendars(db: Session) -> dict:
    service = _service()
    result = {"alumnos": _get_setting(db, "cal_alumnos_id"), "colaboradores": _get_setting(db, "cal_colabs_id")}
    existing = {}
    page_token = None
    while True:
        resp = service.calendarList().list(pageToken=page_token).execute()
        for item in resp.get("items", []):
            existing[item.get("summary")] = item["id"]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    if not result["alumnos"] or result["alumnos"] not in existing.values():
        created = service.calendars().insert(
            body={"summary": CAL_ALUMNOS, "timeZone": settings.tz}
        ).execute()
        result["alumnos"] = created["id"]
        _set_setting(db, "cal_alumnos_id", created["id"])
    if not result["colaboradores"] or result["colaboradores"] not in existing.values():
        created = service.calendars().insert(
            body={"summary": CAL_COLABS, "timeZone": settings.tz}
        ).execute()
        result["colaboradores"] = created["id"]
        _set_setting(db, "cal_colabs_id", created["id"])
    db.commit()
    return result


def _upsert_event(service, calendar_id: str, kind: str, person: dict, event_id: str | None) -> str | None:
    body = event_body(kind, person)
    if not body:
        return None
    if event_id:
        try:
            updated = service.events().update(
                calendarId=calendar_id, eventId=event_id, body=body
            ).execute()
            return updated["id"]
        except Exception:
            pass
    created = service.events().insert(calendarId=calendar_id, body=body).execute()
    return created["id"]


def _delete_event(service, calendar_id: str | None, event_id: str | None) -> None:
    if not calendar_id or not event_id:
        return
    try:
        service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
    except Exception:
        return


def sync_alumno(db: Session, alumno: Alumno) -> str:
    if not has_token():
        db.commit()
        return "local"
    service = _service()
    cals = ensure_calendars(db)
    cal_id = cals["alumnos"]
    if alumno.en_calendario and alumno.fecha_nacimiento:
        alumno.google_event_id = _upsert_event(
            service,
            cal_id,
            "alumno",
            {
                "id": alumno.id,
                "nombre": alumno.nombre,
                "curso": alumno.curso,
                "fecha_nacimiento": alumno.fecha_nacimiento,
            },
            alumno.google_event_id,
        )
        alumno.google_calendar_id = cal_id
        db.commit()
        return "added"
    _delete_event(service, alumno.google_calendar_id or cal_id, alumno.google_event_id)
    alumno.google_event_id = None
    alumno.google_calendar_id = None
    db.commit()
    return "removed"


def sync_colaborador(db: Session, colab: Colaborador) -> str:
    if not has_token():
        db.commit()
        return "local"
    service = _service()
    cals = ensure_calendars(db)
    cal_id = cals["colaboradores"]
    if colab.en_calendario and colab.fecha_nacimiento:
        colab.google_event_id = _upsert_event(
            service,
            cal_id,
            "colaborador",
            {
                "id": colab.id,
                "nombre": colab.nombre,
                "tipo": colab.tipo,
                "rut": colab.rut,
                "fecha_nacimiento": colab.fecha_nacimiento,
            },
            colab.google_event_id,
        )
        colab.google_calendar_id = cal_id
        db.commit()
        return "added"
    _delete_event(service, colab.google_calendar_id or cal_id, colab.google_event_id)
    colab.google_event_id = None
    colab.google_calendar_id = None
    db.commit()
    return "removed"


def sync_all(db: Session) -> dict:
    if not has_token():
        return {"ok": False, "error": "Google Calendar no está conectado. Se guardó el marcado local."}
    added = removed = 0
    for alumno in db.query(Alumno).all():
        before = alumno.google_event_id
        action = sync_alumno(db, alumno)
        if action == "added":
            added += 1
        elif action == "removed" and before:
            removed += 1
    for colab in db.query(Colaborador).all():
        before = colab.google_event_id
        action = sync_colaborador(db, colab)
        if action == "added":
            added += 1
        elif action == "removed" and before:
            removed += 1
    db.add(Activity(kind="sync", message=f"Sincronización: {added} en calendario, {removed} quitados."))
    db.commit()
    return {"ok": True, "added": added, "removed": removed}


def remove_all_from_google(db: Session) -> dict:
    removed = 0
    connected = has_token()
    for alumno in db.query(Alumno).all():
        if alumno.en_calendario or alumno.google_event_id:
            alumno.en_calendario = False
            sync_alumno(db, alumno)
            removed += 1
    for colab in db.query(Colaborador).all():
        if colab.en_calendario or colab.google_event_id:
            colab.en_calendario = False
            sync_colaborador(db, colab)
            removed += 1
    db.add(Activity(kind="sync", message="Se quitaron todas las personas del calendario."))
    db.commit()
    return {"ok": True, "removed": removed, "google": connected}


def log_activity(db: Session, kind: str, message: str) -> None:
    db.add(Activity(kind=kind, message=message))
    db.commit()
