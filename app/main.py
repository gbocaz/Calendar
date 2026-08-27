from __future__ import annotations

import os
from datetime import date

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.config import APP_DIR, settings
from app.database import SessionLocal, get_db, init_db
from app.dates import (
    CURSOS,
    dias_para,
    edad,
    format_fecha,
    parse_fecha,
    proximo_cumple,
    title_es,
    today_chile,
)
from app.google_cal import (
    authorization_url,
    calendar_open_url,
    connected_email,
    disconnect,
    exchange_code,
    google_ready,
    has_token,
    preferred_account,
    remove_all_from_google,
    set_preferred_account,
    sync_alumno,
    sync_all,
    sync_colaborador,
)
from app.icsutil import build_ics
from app.io_files import (
    alumnos_workbook,
    colaboradores_workbook,
    parse_alumnos_excel,
    parse_alumnos_pdf,
    parse_colaboradores_excel,
    parse_colaboradores_pdf,
    plantilla_alumnos,
    plantilla_colaboradores,
)
from app.mailer import (
    daily_enabled,
    gmail_compose_url,
    lists_for,
    mail_configured,
    recipients,
    render_email,
    send_email,
    set_daily_enabled,
    set_recipients,
)
from app.models import Activity, Alumno, Colaborador
from app.seed import seed_if_empty


def _flag(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "on", "yes"}


app = FastAPI(title="Cumpleaños Mary Ward")
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))
templates.env.cache = None
templates.env.filters["fecha"] = format_fecha
templates.env.filters["titulo"] = title_es


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    db = SessionLocal()
    try:
        seed_if_empty(db)
        if os.getenv("TESTING") != "1":
            _start_scheduler()
    finally:
        db.close()


def _start_scheduler() -> None:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from zoneinfo import ZoneInfo

    scheduler = BackgroundScheduler(timezone=ZoneInfo(settings.tz))

    def job() -> None:
        db = SessionLocal()
        try:
            from app.mailer import maybe_send_daily

            maybe_send_daily(db)
        finally:
            db.close()

    scheduler.add_job(
        job,
        CronTrigger(
            hour=settings.daily_email_hour,
            minute=settings.daily_email_minute,
            timezone=ZoneInfo(settings.tz),
        ),
        id="aviso_diario",
        replace_existing=True,
    )
    scheduler.start()
    app.state.scheduler = scheduler


def _ctx(request: Request, **extra):
    data = {
        "request": request,
        "colegio": settings.colegio,
        "hoy": today_chile(),
        "google_ready": google_ready(),
        "google_connected": has_token(),
        "google_email": connected_email(),
        "mail_ready": mail_configured(),
        "cursos": CURSOS,
    }
    data.update(extra)
    return data


def render(request: Request, name: str, **extra):
    return templates.TemplateResponse(request, name, _ctx(request, **extra))


def _alumno_dict(a: Alumno, ref: date | None = None) -> dict:
    ref = ref or today_chile()
    return {
        "id": a.id,
        "nombre": a.nombre,
        "curso": a.curso,
        "fecha_nacimiento": a.fecha_nacimiento,
        "fecha": format_fecha(a.fecha_nacimiento),
        "en_calendario": a.en_calendario,
        "google_event_id": a.google_event_id,
        "edad": edad(a.fecha_nacimiento, ref),
        "dias": dias_para(a.fecha_nacimiento, ref),
        "proximo": format_fecha(proximo_cumple(a.fecha_nacimiento, ref)),
    }


def _colab_dict(c: Colaborador, ref: date | None = None) -> dict:
    ref = ref or today_chile()
    return {
        "id": c.id,
        "rut": c.rut,
        "nombre": c.nombre,
        "nombre_titulo": title_es(c.nombre),
        "tipo": c.tipo,
        "fecha_nacimiento": c.fecha_nacimiento,
        "fecha": format_fecha(c.fecha_nacimiento),
        "estado": c.estado,
        "en_calendario": c.en_calendario,
        "google_event_id": c.google_event_id,
        "edad": edad(c.fecha_nacimiento, ref),
        "dias": dias_para(c.fecha_nacimiento, ref),
        "proximo": format_fecha(proximo_cumple(c.fecha_nacimiento, ref)),
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    hoy = today_chile()
    payload = lists_for(db, hoy)
    proximos = []
    for a in db.query(Alumno).all():
        d = dias_para(a.fecha_nacimiento, hoy)
        if d is None or d == 0 or d > 14:
            continue
        proximos.append({"tipo": "Alumno", "detalle": a.curso, "nombre": a.nombre, "dias": d, "fecha": format_fecha(proximo_cumple(a.fecha_nacimiento, hoy))})
    for c in db.query(Colaborador).all():
        d = dias_para(c.fecha_nacimiento, hoy)
        if d is None or d == 0 or d > 14:
            continue
        proximos.append({"tipo": c.tipo.title(), "detalle": c.tipo.title(), "nombre": title_es(c.nombre), "dias": d, "fecha": format_fecha(proximo_cumple(c.fecha_nacimiento, hoy))})
    proximos.sort(key=lambda x: x["dias"])
    stats = {
        "alumnos": db.query(Alumno).count(),
        "colaboradores": db.query(Colaborador).count(),
        "alumnos_cal": db.query(Alumno).filter(Alumno.en_calendario.is_(True)).count(),
        "colabs_cal": db.query(Colaborador).filter(Colaborador.en_calendario.is_(True)).count(),
        "sin_fecha_colab": db.query(Colaborador).filter(Colaborador.fecha_nacimiento.is_(None)).count(),
    }
    return render(
        request,
        "index.html",
        page="inicio",
        payload=payload,
        proximos=proximos[:24],
        stats=stats,
    )


@app.get("/alumnos", response_class=HTMLResponse)
def page_alumnos(request: Request):
    return render(request, "alumnos.html", page="alumnos")


@app.get("/colaboradores", response_class=HTMLResponse)
def page_colaboradores(request: Request):
    return render(request, "colaboradores.html", page="colaboradores")


@app.get("/calendario", response_class=HTMLResponse)
def page_calendario(request: Request, db: Session = Depends(get_db)):
    stats = {
        "alumnos_cal": db.query(Alumno).filter(Alumno.en_calendario.is_(True)).count(),
        "alumnos_out": db.query(Alumno).filter(Alumno.en_calendario.is_(False)).count(),
        "colabs_cal": db.query(Colaborador).filter(Colaborador.en_calendario.is_(True)).count(),
        "colabs_out": db.query(Colaborador).filter(Colaborador.en_calendario.is_(False)).count(),
    }
    actividad = db.query(Activity).order_by(Activity.created_at.desc()).limit(12).all()
    cuenta = preferred_account(db)
    return render(
        request,
        "calendario.html",
        page="calendario",
        stats=stats,
        actividad=actividad,
        redirect_uri=settings.google_redirect_uri,
        cuenta_google=cuenta,
        calendar_url=calendar_open_url(cuenta),
    )


@app.get("/avisos", response_class=HTMLResponse)
def page_avisos(request: Request, db: Session = Depends(get_db)):
    payload = lists_for(db)
    subject, html, text = render_email(payload)
    to_addr = recipients(db)
    return render(
        request,
        "avisos.html",
        page="avisos",
        subject=subject,
        preview_html=html,
        preview_text=text,
        destinatarios=to_addr,
        compose_url=gmail_compose_url(to_addr, subject, text),
        daily_on=daily_enabled(db),
        hora=f"{settings.daily_email_hour:02d}:{settings.daily_email_minute:02d}",
    )


@app.get("/importar", response_class=HTMLResponse)
def page_importar(request: Request):
    return render(request, "importar.html", page="importar")


@app.get("/api/alumnos")
def api_alumnos(q: str = "", curso: str = "", db: Session = Depends(get_db)):
    query = db.query(Alumno)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Alumno.nombre.ilike(like))
    if curso:
        query = query.filter(Alumno.curso == curso)
    rows = query.order_by(Alumno.curso, Alumno.nombre).all()
    return {"items": [_alumno_dict(a) for a in rows], "total": len(rows)}


@app.post("/api/alumnos")
def api_alumnos_create(
    nombre: str = Form(...),
    curso: str = Form(...),
    fecha_nacimiento: str = Form(""),
    en_calendario: str = Form("1"),
    db: Session = Depends(get_db),
):
    fecha = parse_fecha(fecha_nacimiento)
    alumno = Alumno(
        nombre=nombre.strip(),
        curso=curso.strip(),
        fecha_nacimiento=fecha,
        en_calendario=_flag(en_calendario) and bool(fecha),
    )
    db.add(alumno)
    db.commit()
    db.refresh(alumno)
    if alumno.en_calendario:
        sync_alumno(db, alumno)
    return _alumno_dict(alumno)


@app.post("/api/alumnos/{alumno_id}")
def api_alumnos_update(
    alumno_id: int,
    nombre: str = Form(...),
    curso: str = Form(...),
    fecha_nacimiento: str = Form(""),
    en_calendario: str = Form("1"),
    db: Session = Depends(get_db),
):
    alumno = db.get(Alumno, alumno_id)
    if not alumno:
        raise HTTPException(404, "Alumno no encontrado")
    alumno.nombre = nombre.strip()
    alumno.curso = curso.strip()
    alumno.fecha_nacimiento = parse_fecha(fecha_nacimiento)
    alumno.en_calendario = _flag(en_calendario) and bool(alumno.fecha_nacimiento)
    db.commit()
    sync_alumno(db, alumno)
    return _alumno_dict(alumno)


@app.post("/api/alumnos/{alumno_id}/calendario")
def api_alumnos_cal(alumno_id: int, enabled: str = Form(...), db: Session = Depends(get_db)):
    alumno = db.get(Alumno, alumno_id)
    if not alumno:
        raise HTTPException(404, "Alumno no encontrado")
    on = _flag(enabled)
    if on and not alumno.fecha_nacimiento:
        raise HTTPException(400, "Falta fecha de nacimiento")
    alumno.en_calendario = on
    action = sync_alumno(db, alumno)
    return {"ok": True, "action": action, "item": _alumno_dict(alumno)}


@app.post("/api/alumnos/{alumno_id}/eliminar")
def api_alumnos_delete(alumno_id: int, db: Session = Depends(get_db)):
    alumno = db.get(Alumno, alumno_id)
    if not alumno:
        raise HTTPException(404, "Alumno no encontrado")
    alumno.en_calendario = False
    sync_alumno(db, alumno)
    db.delete(alumno)
    db.commit()
    return {"ok": True}


@app.get("/api/colaboradores")
def api_colabs(q: str = "", tipo: str = "", db: Session = Depends(get_db)):
    query = db.query(Colaborador)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Colaborador.nombre.ilike(like) | Colaborador.rut.ilike(like))
    if tipo:
        query = query.filter(Colaborador.tipo == tipo.upper())
    rows = query.order_by(Colaborador.nombre).all()
    return {"items": [_colab_dict(c) for c in rows], "total": len(rows)}


@app.post("/api/colaboradores")
def api_colabs_create(
    rut: str = Form(...),
    nombre: str = Form(...),
    tipo: str = Form(...),
    fecha_nacimiento: str = Form(""),
    estado: str = Form("ACTIVO"),
    en_calendario: str = Form("1"),
    db: Session = Depends(get_db),
):
    if db.query(Colaborador).filter(Colaborador.rut == rut.strip()).first():
        raise HTTPException(400, "Ya existe un colaborador con ese RUT")
    fecha = parse_fecha(fecha_nacimiento)
    colab = Colaborador(
        rut=rut.strip(),
        nombre=nombre.strip(),
        tipo=tipo.strip().upper(),
        fecha_nacimiento=fecha,
        estado=estado.strip().upper() or "ACTIVO",
        en_calendario=_flag(en_calendario) and bool(fecha),
    )
    db.add(colab)
    db.commit()
    db.refresh(colab)
    if colab.en_calendario:
        sync_colaborador(db, colab)
    return _colab_dict(colab)


@app.post("/api/colaboradores/{colab_id}")
def api_colabs_update(
    colab_id: int,
    rut: str = Form(...),
    nombre: str = Form(...),
    tipo: str = Form(...),
    fecha_nacimiento: str = Form(""),
    estado: str = Form("ACTIVO"),
    en_calendario: str = Form("1"),
    db: Session = Depends(get_db),
):
    colab = db.get(Colaborador, colab_id)
    if not colab:
        raise HTTPException(404, "Colaborador no encontrado")
    colab.rut = rut.strip()
    colab.nombre = nombre.strip()
    colab.tipo = tipo.strip().upper()
    colab.fecha_nacimiento = parse_fecha(fecha_nacimiento)
    colab.estado = estado.strip().upper() or "ACTIVO"
    colab.en_calendario = _flag(en_calendario) and bool(colab.fecha_nacimiento)
    db.commit()
    sync_colaborador(db, colab)
    return _colab_dict(colab)


@app.post("/api/colaboradores/{colab_id}/calendario")
def api_colabs_cal(colab_id: int, enabled: str = Form(...), db: Session = Depends(get_db)):
    colab = db.get(Colaborador, colab_id)
    if not colab:
        raise HTTPException(404, "Colaborador no encontrado")
    on = _flag(enabled)
    if on and not colab.fecha_nacimiento:
        raise HTTPException(400, "Falta fecha de nacimiento")
    colab.en_calendario = on
    action = sync_colaborador(db, colab)
    return {"ok": True, "action": action, "item": _colab_dict(colab)}


@app.post("/api/colaboradores/{colab_id}/eliminar")
def api_colabs_delete(colab_id: int, db: Session = Depends(get_db)):
    colab = db.get(Colaborador, colab_id)
    if not colab:
        raise HTTPException(404, "Colaborador no encontrado")
    colab.en_calendario = False
    sync_colaborador(db, colab)
    db.delete(colab)
    db.commit()
    return {"ok": True}


@app.post("/api/calendario/sincronizar")
def api_sync(db: Session = Depends(get_db)):
    return sync_all(db)


@app.post("/api/calendario/quitar-todos")
def api_unsync(db: Session = Depends(get_db)):
    return remove_all_from_google(db)


@app.post("/api/calendario/cuenta")
def api_guardar_cuenta(cuenta: str = Form(""), db: Session = Depends(get_db)):
    set_preferred_account(db, cuenta)
    db.add(Activity(kind="oauth", message=f"Correo de Calendar guardado: {cuenta.strip() or 'ninguno'}."))
    db.commit()
    return RedirectResponse("/calendario", status_code=303)


@app.post("/api/calendario/marcar-todos")
def api_mark_all(kind: str = Form("todos"), enabled: str = Form("true"), db: Session = Depends(get_db)):
    on = _flag(enabled)
    n = 0
    if kind in {"todos", "alumnos"}:
        for alumno in db.query(Alumno).all():
            alumno.en_calendario = bool(on and alumno.fecha_nacimiento)
            n += 1
            sync_alumno(db, alumno)
    if kind in {"todos", "colaboradores"}:
        for colab in db.query(Colaborador).all():
            colab.en_calendario = bool(on and colab.fecha_nacimiento)
            n += 1
            sync_colaborador(db, colab)
    return {"ok": True, "count": n, "enabled": on}


@app.get("/api/calendario/ics")
def api_ics(kind: str = "todos", db: Session = Depends(get_db)):
    alumnos = [_alumno_dict(a) | {"fecha_nacimiento": a.fecha_nacimiento, "en_calendario": a.en_calendario, "id": a.id, "nombre": a.nombre, "curso": a.curso} for a in db.query(Alumno).all()]
    colabs = [_colab_dict(c) | {"fecha_nacimiento": c.fecha_nacimiento, "en_calendario": c.en_calendario, "id": c.id, "nombre": c.nombre, "tipo": c.tipo, "rut": c.rut} for c in db.query(Colaborador).all()]
    if kind == "alumnos":
        colabs = []
    if kind == "colaboradores":
        alumnos = []
    data = build_ics(alumnos, colabs)
    filename = f"cumpleanos-maryward-{kind}.ics"
    return Response(content=data, media_type="text/calendar", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/oauth/google")
def oauth_google(cuenta: str = ""):
    try:
        return RedirectResponse(authorization_url(cuenta))
    except Exception as exc:
        raise HTTPException(400, str(exc))


@app.get("/oauth/google/callback")
def oauth_callback(code: str = "", error: str = ""):
    if error:
        return RedirectResponse("/calendario?error=" + error)
    if not code:
        raise HTTPException(400, "No se recibió el código de Google")
    email = exchange_code(code)
    db = SessionLocal()
    try:
        if email:
            set_preferred_account(db, email)
        db.add(Activity(kind="oauth", message=f"Cuenta Google conectada: {email or 'sin correo visible'}."))
        db.commit()
    finally:
        db.close()
    return RedirectResponse("/calendario?ok=conectado")


@app.post("/oauth/google/salir")
def oauth_logout():
    disconnect()
    return RedirectResponse("/calendario", status_code=303)


@app.post("/api/avisos/config")
def api_avisos_config(
    destinatarios: str = Form(""),
    daily_on: str = Form("1"),
    db: Session = Depends(get_db),
):
    set_recipients(db, destinatarios)
    set_daily_enabled(db, daily_on in {"1", "true", "on"})
    return {"ok": True}


@app.post("/api/avisos/enviar")
def api_avisos_enviar(db: Session = Depends(get_db)):
    return send_email(db)


@app.get("/api/avisos/preview")
def api_avisos_preview(db: Session = Depends(get_db)):
    payload = lists_for(db)
    subject, html, text = render_email(payload)
    to_addr = recipients(db)
    return {
        "subject": subject,
        "html": html,
        "text": text,
        "compose_url": gmail_compose_url(to_addr, subject, text),
        "payload": {
            "alumnos": payload["alumnos"],
            "colaboradores": payload["colaboradores"],
            "fecha": payload["fecha"].isoformat(),
        },
    }


@app.get("/api/exportar/alumnos.xlsx")
def export_alumnos(db: Session = Depends(get_db)):
    rows = [_alumno_dict(a) for a in db.query(Alumno).all()]
    data = alumnos_workbook(rows)
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="cumpleanos-alumnos.xlsx"'})


@app.get("/api/exportar/colaboradores.xlsx")
def export_colabs(db: Session = Depends(get_db)):
    rows = [_colab_dict(c) for c in db.query(Colaborador).all()]
    data = colaboradores_workbook(rows)
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="cumpleanos-colaboradores.xlsx"'})


@app.get("/api/plantilla/alumnos.xlsx")
def tpl_alumnos():
    return Response(content=plantilla_alumnos(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="plantilla-alumnos.xlsx"'})


@app.get("/api/plantilla/colaboradores.xlsx")
def tpl_colabs():
    return Response(content=plantilla_colaboradores(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="plantilla-colaboradores.xlsx"'})


def _merge_alumnos(db: Session, items: list[dict], replace: bool) -> dict:
    if replace:
        for a in db.query(Alumno).all():
            a.en_calendario = False
            sync_alumno(db, a)
            db.delete(a)
        db.commit()
    created = updated = 0
    for item in items:
        existing = (
            db.query(Alumno)
            .filter(Alumno.nombre == item["nombre"], Alumno.curso == item["curso"])
            .first()
        )
        if existing:
            existing.fecha_nacimiento = item.get("fecha_nacimiento")
            existing.en_calendario = item.get("en_calendario", True) and bool(existing.fecha_nacimiento)
            updated += 1
            sync_alumno(db, existing)
        else:
            alumno = Alumno(
                nombre=item["nombre"],
                curso=item["curso"],
                fecha_nacimiento=item.get("fecha_nacimiento"),
                en_calendario=item.get("en_calendario", True) and bool(item.get("fecha_nacimiento")),
            )
            db.add(alumno)
            db.commit()
            db.refresh(alumno)
            if alumno.en_calendario:
                sync_alumno(db, alumno)
            created += 1
    db.commit()
    return {"ok": True, "created": created, "updated": updated, "total": len(items)}


def _merge_colabs(db: Session, items: list[dict], replace: bool) -> dict:
    if replace:
        for c in db.query(Colaborador).all():
            c.en_calendario = False
            sync_colaborador(db, c)
            db.delete(c)
        db.commit()
    created = updated = 0
    for item in items:
        existing = db.query(Colaborador).filter(Colaborador.rut == item["rut"]).first()
        if existing:
            existing.nombre = item["nombre"]
            existing.tipo = item["tipo"]
            existing.fecha_nacimiento = item.get("fecha_nacimiento")
            existing.estado = item.get("estado") or "ACTIVO"
            existing.en_calendario = item.get("en_calendario", True) and bool(existing.fecha_nacimiento)
            updated += 1
            sync_colaborador(db, existing)
        else:
            colab = Colaborador(
                rut=item["rut"],
                nombre=item["nombre"],
                tipo=item["tipo"],
                fecha_nacimiento=item.get("fecha_nacimiento"),
                estado=item.get("estado") or "ACTIVO",
                en_calendario=item.get("en_calendario", True) and bool(item.get("fecha_nacimiento")),
            )
            db.add(colab)
            db.commit()
            db.refresh(colab)
            if colab.en_calendario:
                sync_colaborador(db, colab)
            created += 1
    db.commit()
    return {"ok": True, "created": created, "updated": updated, "total": len(items)}


@app.post("/api/importar/alumnos")
async def import_alumnos(archivo: UploadFile = File(...), reemplazar: str = Form("0"), db: Session = Depends(get_db)):
    content = await archivo.read()
    name = (archivo.filename or "").lower()
    if name.endswith(".pdf"):
        items = parse_alumnos_pdf(content)
    else:
        items = parse_alumnos_excel(content)
    if not items:
        raise HTTPException(400, "No se encontraron alumnos en el archivo")
    return _merge_alumnos(db, items, reemplazar in {"1", "true", "on"})


@app.post("/api/importar/colaboradores")
async def import_colabs(archivo: UploadFile = File(...), reemplazar: str = Form("0"), db: Session = Depends(get_db)):
    content = await archivo.read()
    name = (archivo.filename or "").lower()
    if name.endswith(".pdf"):
        items = parse_colaboradores_pdf(content)
    else:
        items = parse_colaboradores_excel(content)
    if not items:
        raise HTTPException(400, "No se encontraron colaboradores en el archivo")
    return _merge_colabs(db, items, reemplazar in {"1", "true", "on"})


@app.get("/salud")
def salud(db: Session = Depends(get_db)):
    return {
        "ok": True,
        "alumnos": db.query(Alumno).count(),
        "colaboradores": db.query(Colaborador).count(),
        "hoy": today_chile().isoformat(),
    }
