from __future__ import annotations

import smtplib
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.config import settings
from app.dates import edad, format_fecha, title_es, today_chile
from app.models import Activity, Alumno, Colaborador, Setting


def mail_configured() -> bool:
    from app.google_cal import has_token

    return has_token() or bool(settings.gmail_address and settings.gmail_app_password)


def gmail_compose_url(to_addr: str, subject: str, text: str) -> str:
    return (
        "https://mail.google.com/mail/?view=cm&fs=1"
        f"&to={quote(to_addr or '')}"
        f"&su={quote(subject)}"
        f"&body={quote(text[:1800])}"
    )


def recipients(db: Session) -> str:
    row = db.get(Setting, "notify_email")
    value = (row.value if row else "") or settings.notify_email
    return value.strip()


def set_recipients(db: Session, value: str) -> None:
    row = db.get(Setting, "notify_email")
    if row:
        row.value = value.strip()
    else:
        db.add(Setting(key="notify_email", value=value.strip()))
    db.commit()


def daily_enabled(db: Session) -> bool:
    row = db.get(Setting, "daily_email_enabled")
    if not row:
        return True
    return row.value not in {"0", "false", "no"}


def set_daily_enabled(db: Session, enabled: bool) -> None:
    row = db.get(Setting, "daily_email_enabled")
    value = "1" if enabled else "0"
    if row:
        row.value = value
    else:
        db.add(Setting(key="daily_email_enabled", value=value))
    db.commit()


def _person_alumno(a: Alumno, ref: date) -> dict:
    return {
        "nombre": a.nombre,
        "curso": a.curso,
        "fecha": format_fecha(a.fecha_nacimiento),
        "edad": edad(a.fecha_nacimiento, ref),
    }


def _person_colab(c: Colaborador, ref: date) -> dict:
    return {
        "nombre": title_es(c.nombre),
        "tipo": c.tipo.title(),
        "fecha": format_fecha(c.fecha_nacimiento),
        "edad": edad(c.fecha_nacimiento, ref),
        "rut": c.rut,
    }


def lists_for(db: Session, ref: date | None = None) -> dict:
    from app.dates import cumple_ese_dia

    ref = ref or today_chile()
    alumnos = [
        _person_alumno(a, ref)
        for a in db.query(Alumno).order_by(Alumno.curso, Alumno.nombre)
        if cumple_ese_dia(a.fecha_nacimiento, ref)
    ]
    colaboradores = [
        _person_colab(c, ref)
        for c in db.query(Colaborador).order_by(Colaborador.tipo, Colaborador.nombre)
        if cumple_ese_dia(c.fecha_nacimiento, ref) and (c.estado or "ACTIVO").upper() == "ACTIVO"
    ]
    return {"fecha": ref, "alumnos": alumnos, "colaboradores": colaboradores}


def render_email(payload: dict) -> tuple[str, str, str]:
    fecha: date = payload["fecha"]
    fecha_txt = fecha.strftime("%d-%m-%Y")
    alumnos = payload["alumnos"]
    colaboradores = payload["colaboradores"]
    n = len(alumnos) + len(colaboradores)
    subject = f"Cumpleaños de hoy {fecha_txt} — Mary Ward ({n})"

    def items_html(rows, kind: str) -> str:
        if not rows:
            return "<p class='empty'>No hay registros para hoy.</p>"
        if kind == "colab":
            lis = "".join(
                f"<li><strong>{r['nombre']}</strong> · {r['tipo']}"
                f" · cumple {r['edad']} años"
                f"<span class='meta'>Nació el {r['fecha']}</span></li>"
                for r in rows
            )
        else:
            lis = "".join(
                f"<li><strong>{r['nombre']}</strong> · {r['curso']}"
                f" · cumple {r['edad']} años"
                f"<span class='meta'>Nació el {r['fecha']}</span></li>"
                for r in rows
            )
        return f"<ul>{lis}</ul>"

    html = f"""
    <html>
    <body style="margin:0;background:#f4efe8;font-family:Georgia,serif;color:#1c1410;">
      <div style="max-width:640px;margin:24px auto;background:#fffaf4;border:1px solid #e4d5c8;border-radius:18px;overflow:hidden;">
        <div style="background:#6B1D36;color:#fff;padding:22px 28px;">
          <div style="letter-spacing:.18em;font-size:11px;text-transform:uppercase;opacity:.85;">Colegio Bicentenario Mary Ward</div>
          <h1 style="margin:8px 0 0;font-size:26px;">Cumpleaños de hoy</h1>
          <p style="margin:6px 0 0;opacity:.9;">{fecha_txt}</p>
        </div>
        <div style="padding:24px 28px;">
          <h2 style="color:#6B1D36;font-size:18px;margin:0 0 8px;">Colaboradores ({len(colaboradores)})</h2>
          <p style="margin:0 0 12px;color:#5c4c45;font-size:14px;">Docentes y asistentes de la educación.</p>
          {items_html(colaboradores, "colab")}
          <h2 style="color:#6B1D36;font-size:18px;margin:28px 0 8px;">Alumnos ({len(alumnos)})</h2>
          <p style="margin:0 0 12px;color:#5c4c45;font-size:14px;">Con curso, para el saludo en la jornada.</p>
          {items_html(alumnos, "alumno")}
        </div>
        <div style="padding:14px 28px 22px;color:#7a6a63;font-size:12px;border-top:1px solid #eadfd6;">
          Aviso automático del sistema de cumpleaños Mary Ward.
        </div>
      </div>
    </body>
    </html>
    """
    text_colab = (
        "\n".join(f"- {r['nombre']} ({r['tipo']}) — {r['edad']} años" for r in colaboradores)
        or "No hay colaboradores de cumpleaños hoy."
    )
    text_alumnos = (
        "\n".join(f"- {r['nombre']} — {r['curso']} — {r['edad']} años" for r in alumnos)
        or "No hay alumnos de cumpleaños hoy."
    )
    text = (
        f"Colegio Bicentenario Mary Ward\nCumpleaños de hoy {fecha_txt}\n\n"
        f"COLABORADORES\n{text_colab}\n\nALUMNOS\n{text_alumnos}\n"
    )
    return subject, html, text


def send_email(db: Session, payload: dict | None = None, to_override: str | None = None) -> dict:
    payload = payload or lists_for(db)
    to_addr = (to_override or recipients(db) or "").strip()
    subject, html, text = render_email(payload)
    compose = gmail_compose_url(to_addr, subject, text)
    if not to_addr:
        return {
            "ok": False,
            "error": "Escribe a quién enviar (no se pide clave del destinatario).",
            "compose_url": compose,
            "subject": subject,
        }
    from app.google_cal import connected_email, has_token, send_via_gmail

    if has_token():
        sender = send_via_gmail(to_addr, subject, html, text)
        db.add(Activity(kind="email", message=f"Aviso enviado desde {sender} a {to_addr}."))
        db.commit()
        return {"ok": True, "to": to_addr, "from": sender, "subject": subject, "method": "google"}
    if settings.gmail_address and settings.gmail_app_password:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{settings.notify_name} <{settings.gmail_address}>"
        msg["To"] = to_addr
        msg.attach(MIMEText(text, "plain", "utf-8"))
        msg.attach(MIMEText(html, "html", "utf-8"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(settings.gmail_address, settings.gmail_app_password)
            smtp.sendmail(settings.gmail_address, [x.strip() for x in to_addr.split(",")], msg.as_string())
        db.add(Activity(kind="email", message=f"Aviso enviado a {to_addr} ({payload['fecha']})."))
        db.commit()
        return {"ok": True, "to": to_addr, "subject": subject, "method": "smtp"}
    return {
        "ok": False,
        "error": "Sin cuenta Google conectada. Se abre un borrador en Gmail: eliges el correo y envías, sin clave en este sistema.",
        "compose_url": compose,
        "subject": subject,
        "to": to_addr,
    }


def maybe_send_daily(db: Session) -> dict:
    if not daily_enabled(db):
        return {"ok": False, "skipped": "disabled"}
    payload = lists_for(db)
    if not payload["alumnos"] and not payload["colaboradores"]:
        return {"ok": True, "skipped": "empty"}
    return send_email(db, payload)
