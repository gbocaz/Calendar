# Cumpleaños Mary Ward

Sistema local para el **Colegio Bicentenario Mary Ward**: ordena las fechas de cumpleaños de alumnos y colaboradores (docentes y asistentes), las publica en Google Calendar y envía cada mañana un correo con ambos listados.

Los datos iniciales salen de:

- PDF de cumpleaños de **alumnos** (803 registros, con curso)
- PDF del sistema de licencias de **colaboradores** (121 docentes y asistentes)

## Qué hace

- Panel para ver **quién cumple años hoy** y los próximos 14 días
- Agregar, editar o sacar alumnos y colaboradores
- Interruptor por persona para **incluirla o quitarla de Google Calendar**
- Excel de salida **ordenado por mes y día**
- Importación de Excel o de los mismos PDF
- Archivo `.ics` si aún no está conectada la cuenta de Google
- Aviso diario a las **07:00 hora de Chile** con:
  - listado de colaboradores
  - listado de alumnos **con su curso**

## Cómo ejecutarlo

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Abre [http://localhost:8000](http://localhost:8000).

## Google Calendar

1. En [Google Cloud Console](https://console.cloud.google.com/) crea un proyecto y activa **Google Calendar API**.
2. Crea un cliente OAuth de tipo **aplicación web**.
3. URI de redirección: `http://localhost:8000/oauth/google/callback`
4. Copia `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` al archivo `.env`.
5. En la pantalla **Google Calendar** de la app pulsa **Conectar**.

La app crea dos calendarios:

- `Cumpleaños Alumnos — Mary Ward`
- `Cumpleaños Colaboradores — Mary Ward`

Cada evento se repite todos los años. Si quitas a una persona (interruptor o botón Sacar), el evento se borra.

Sin OAuth todavía puedes **descargar el ICS** e importarlo en Google Calendar: Configuración → Importar y exportar.

## Correo diario

Usa Gmail con una [contraseña de aplicación](https://myaccount.google.com/apppasswords):

```
GMAIL_ADDRESS=gbocaz@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
NOTIFY_EMAIL=inspectoria@colegio.cl, direccion@colegio.cl
```

En **Aviso diario** se puede guardar destinatarios, previsualizar el correo de hoy y enviarlo al momento.

## Pruebas

```bash
TESTING=1 pytest -q
```
