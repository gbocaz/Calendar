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

## Google Calendar (cuenta que tú elijas)

En **Google Calendar** escribe el Gmail que debe guardar los eventos y pulsa **Conectar esa cuenta**. Google muestra el selector de cuentas; esta app no pide la clave.

Si aún no hay OAuth, descarga el `.ics` e impórtalo en el Calendar de ese mismo correo: Configuración → Importar.

1. En [Google Cloud Console](https://console.cloud.google.com/) crea un proyecto y activa **Google Calendar API** y **Gmail API**.
2. Crea un cliente OAuth de tipo **aplicación web**.
3. URI de redirección: `http://localhost:8000/oauth/google/callback`
4. Copia `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` al archivo `.env`.

La app crea dos calendarios en la cuenta conectada:

- `Cumpleaños Alumnos — Mary Ward`
- `Cumpleaños Colaboradores — Mary Ward`

## Correo diario (sin clave del destinatario)

En **Aviso diario** escribes a quién avisar. No se pide contraseña de esos correos.

- Con Google conectado, el aviso sale **desde esa cuenta**.
- Sin conectar, **Abrir borrador en Gmail** arma el mensaje para que lo envíes tú desde el correo que elijas.

## Pruebas

```bash
TESTING=1 pytest -q
```
