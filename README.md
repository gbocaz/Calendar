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

## Cómo activar OAuth (validar una cuenta de Google)

Hace falta un **cliente OAuth** en Google Cloud. La app no pide la clave del Gmail: Google muestra su propia pantalla y tú eliges la cuenta.

### 1. Proyecto y APIs

1. Entra a [Google Cloud Console](https://console.cloud.google.com/) con el Gmail que va a administrar esto (puede ser `gbocaz@gmail.com`).
2. Crea un proyecto, por ejemplo `Mary Ward Cumpleaños`.
3. En **APIs y servicios → Biblioteca** activa:
   - **Google Calendar API**
   - **Gmail API**

### 2. Pantalla de consentimiento

1. **APIs y servicios → Pantalla de consentimiento de OAuth**.
2. Tipo de usuario: **Externo** (con una cuenta @gmail.com es lo habitual).
3. Completa nombre de la app, correo de asistencia y de desarrollador.
4. En **Ámbitos** no hace falta agregar nada a mano; la app pide calendario, enviar correo y ver el email.
5. En **Usuarios de prueba** agrega **el Gmail que quieres validar** (el del Calendar del colegio). Sin este paso Google bloquea el acceso mientras la app está en modo prueba.
6. Guarda. No hace falta publicarla: con usuarios de prueba basta.

### 3. Credenciales OAuth (aplicación web)

1. **APIs y servicios → Credenciales → Crear credenciales → ID de cliente de OAuth**.
2. Tipo: **Aplicación web**.
3. Nombre: `Cumpleaños Mary Ward`.
4. **Orígenes de JavaScript autorizados:**
   - `http://localhost:8000`
5. **URIs de redirección autorizados:**
   - `http://localhost:8000/oauth/google/callback`
6. Crear. Copia el **ID de cliente** y el **secreto de cliente**.

Si más adelante publicas la app en otro dominio, agrega también ese origen y  
`https://TU-DOMINIO/oauth/google/callback`.

### 4. Pegar las claves en la app

En la carpeta del proyecto:

```bash
cp .env.example .env
```

Edita `.env`:

```
GOOGLE_CLIENT_ID=el-id-que-copiaste.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=el-secreto-que-copiaste
GOOGLE_REDIRECT_URI=http://localhost:8000/oauth/google/callback
```

Reinicia el servidor:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Tiene que ser el puerto **8000**, porque coincide con la URI de redirección.

### 5. Validar la cuenta

1. Abre http://localhost:8000/calendario
2. Escribe el Gmail a conectar (el mismo que pusiste como usuario de prueba).
3. Pulsa **Conectar esa cuenta** (el botón aparece cuando `.env` tiene el ID y el secreto).
4. Google muestra el selector de cuentas: elige esa, acepta calendario y Gmail.
5. Vuelves a la app y debe verse **Cuenta autorizada ahora: ese@gmail.com**.

A partir de ahí, **Sincronizar marcados** crea los calendarios `Cumpleaños Alumnos — Mary Ward` y `Cumpleaños Colaboradores — Mary Ward` **dentro de esa cuenta**.

### Si Google muestra un error

| Mensaje | Qué hacer |
| --- | --- |
| *Error 400: redirect_uri_mismatch* | La URI tiene que ser exactamente `http://localhost:8000/oauth/google/callback` |
| *Access blocked* / *La app no está verificada* | Agrega ese Gmail en **Usuarios de prueba** y entra con esa misma cuenta |
| No aparece **Conectar esa cuenta** | Falta `.env` o no reiniciaste el servidor |
| *This app is blocked* | Revisa que Calendar API y Gmail API estén habilitadas en el mismo proyecto |

## Correo diario (sin clave del destinatario)

En **Aviso diario** escribes a quién avisar. No se pide contraseña de esos correos.

- Con Google conectado, el aviso sale **desde esa cuenta**.
- Sin conectar, **Abrir borrador en Gmail** arma el mensaje para que lo envíes tú desde el correo que elijas.

## Pruebas

```bash
TESTING=1 pytest -q
```
