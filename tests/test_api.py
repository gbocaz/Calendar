from datetime import date

from app.dates import today_chile
from app.io_files import alumnos_workbook


def test_salud_y_carga_inicial(client):
    data = client.get("/salud").json()
    assert data["ok"] is True
    assert data["alumnos"] == 803
    assert data["colaboradores"] == 121


def test_inicio_muestra_cumpleanos(client):
    page = client.get("/")
    assert page.status_code == 200
    html = page.text
    assert "Mary Ward" in html
    hoy = today_chile()
    if hoy == date(2026, 8, 27):
        assert "Pastén" in html or "Pasten" in html
        assert "Campos Campos" in html
        assert "4º Medio A" in html


def test_agregar_y_sacar_alumno_del_calendario(client):
    created = client.post(
        "/api/alumnos",
        data={
            "nombre": "Alumno Prueba Calendar",
            "curso": "1º Básico A",
            "fecha_nacimiento": "15-03-2019",
            "en_calendario": "1",
        },
    )
    assert created.status_code == 200
    alumno_id = created.json()["id"]
    assert created.json()["en_calendario"] is True

    off = client.post(f"/api/alumnos/{alumno_id}/calendario", data={"enabled": "false"})
    assert off.status_code == 200
    assert off.json()["item"]["en_calendario"] is False

    on = client.post(f"/api/alumnos/{alumno_id}/calendario", data={"enabled": "true"})
    assert on.json()["item"]["en_calendario"] is True

    deleted = client.post(f"/api/alumnos/{alumno_id}/eliminar")
    assert deleted.json()["ok"] is True
    leftover = [a for a in client.get("/api/alumnos").json()["items"] if a["id"] == alumno_id]
    assert leftover == []


def test_agregar_y_sacar_colaborador(client):
    created = client.post(
        "/api/colaboradores",
        data={
            "rut": "11.111.111-1",
            "nombre": "Colaborador Prueba",
            "tipo": "DOCENTE",
            "fecha_nacimiento": "01-02-1980",
            "en_calendario": "1",
        },
    )
    assert created.status_code == 200
    colab_id = created.json()["id"]
    off = client.post(f"/api/colaboradores/{colab_id}/calendario", data={"enabled": "0"})
    assert off.json()["item"]["en_calendario"] is False
    client.post(f"/api/colaboradores/{colab_id}/eliminar")
    ruts = [c["rut"] for c in client.get("/api/colaboradores").json()["items"]]
    assert "11.111.111-1" not in ruts


def test_excel_ordenado_e_ics(client):
    xlsx = client.get("/api/exportar/alumnos.xlsx")
    assert xlsx.status_code == 200
    assert xlsx.headers["content-type"].startswith("application/vnd.openxmlformats")
    ics = client.get("/api/calendario/ics?kind=todos")
    assert ics.status_code == 200
    body = ics.text
    assert "BEGIN:VEVENT" in body
    assert "Mary Ward" in body or "maryward" in body.lower()


def test_preview_correo(client):
    data = client.get("/api/avisos/preview").json()
    assert "subject" in data
    assert "alumnos" in data["payload"]
    assert "colaboradores" in data["payload"]
    assert "mail.google.com" in data["compose_url"]


def test_enviar_sin_clave_abre_borrador(client):
    client.post("/api/avisos/config", data={"destinatarios": "inspectoria@colegio.cl", "daily_on": "0"})
    data = client.post("/api/avisos/enviar").json()
    assert data["ok"] is False
    assert "compose_url" in data
    assert "inspectoria" in data["compose_url"]
    page = client.get("/avisos")
    assert page.status_code == 200
    assert "Abrir borrador en Gmail" in page.text
    assert "No se pide clave" in page.text


def test_pagina_calendar_elige_cuenta(client):
    page = client.get("/calendario")
    assert page.status_code == 200
    assert "Correo de Google a conectar" in page.text
    saved = client.post(
        "/api/calendario/cuenta",
        data={"cuenta": "gbocaz@gmail.com"},
        follow_redirects=True,
    )
    assert saved.status_code == 200
    assert "gbocaz@gmail.com" in saved.text
    assert "Pasar el sistema a ese Calendar" in saved.text


def test_importar_excel_alumno(client):
    content = alumnos_workbook(
        [
            {
                "nombre": "Importado Excel Test",
                "curso": "2º Básico B",
                "fecha_nacimiento": date(2018, 5, 4),
                "en_calendario": True,
            }
        ]
    )
    res = client.post(
        "/api/importar/alumnos",
        files={"archivo": ("alumnos.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"reemplazar": "0"},
    )
    assert res.status_code == 200
    assert res.json()["created"] >= 1
    names = [a["nombre"] for a in client.get("/api/alumnos", params={"q": "Importado Excel"}).json()["items"]]
    assert "Importado Excel Test" in names
    alumno_id = client.get("/api/alumnos", params={"q": "Importado Excel"}).json()["items"][0]["id"]
    client.post(f"/api/alumnos/{alumno_id}/eliminar")
