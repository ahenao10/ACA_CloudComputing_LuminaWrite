# Lumina Write (ACA — Cloud Computing)

**Lumina Write** es un laboratorio web de práctica y evaluación de escritura en inglés (niveles **CEFR A1 a C2**) asistido por IA. Permite generar prompts diarios personalizados, recibir correcciones detalladas con comparación *Side-by-Side*, practicar vocabulario español → inglés, realizar quizzes de retención y consultar el historial y progreso en un calendario.

---

## Arquitectura

La aplicación está migrada para ejecutarse completamente en una instancia **AWS EC2** usando **Docker Compose** y una base de datos **MariaDB local** (sin dependencias de Supabase, Render ni Vercel):

```text
Navegador (Usuario)
        │
        ▼  Puerto 80 (HTTP)
┌───────────────────────────────────────┐
│  frontend (nginx:alpine)              │
│  • Sirve la SPA React/Vite (dist/)    │
│  • Proxy /api/*  ──►  backend:8000    │
└──────────────────┬────────────────────┘
                   │ Red interna Docker
                   ▼
┌───────────────────────────────────────┐
│  backend (python:3.12-slim / FastAPI) │
│  • Auth JWT + bcrypt (sin Supabase)   │
│  • API REST + evaluación IA           │────► Google Gemini API (fallback Groq)
└──────────────────┬────────────────────┘
                   │ Red interna Docker
                   ▼
┌───────────────────────────────────────┐
│  db (mariadb:10.11)                   │
│  • Tablas: users, profiles,           │
│    writing_entries                    │
│  • Volumen persistente: mariadb_data  │
└───────────────────────────────────────┘
```

### Estructura del proyecto
- `backend/`
  - `main.py` — Arranque de FastAPI, CORS, `lifespan` y registro de routers.
  - `config.py` — Carga de variables de entorno y configuración centralizada.
  - `auth.py` — Hash de contraseñas (`bcrypt`), JWT y extracción de tokens Bearer.
  - `database.py` — Conexión a MariaDB (`PyMySQL`), inicialización de tablas, seed del usuario de prueba y queries CRUD.
  - `schemas.py` — Modelos Pydantic de entrada y salida.
  - `ai_service.py` — Cliente de Google Gemini con fallback a Groq y carga de `prompt.md`.
  - `routers/` — Endpoints separados por dominio:
    - `auth.py` (`/api/auth/*`, `/api/profile`)
    - `entries.py` (`/api/entries/*`)
    - `writing.py` (`/api/generate-prompt`, `/api/evaluate`, `/api/quiz/generate`)
    - `vocabulary.py` (`/api/vocabulary/*`)
  - `schema.sql` — Esquema SQL de referencia para MariaDB.
  - `create_user.py` — Script CLI para crear o actualizar usuarios manualmente.
  - `Dockerfile` — Imagen ligera `python:3.12-slim` (1 worker de Uvicorn para 1 GB de RAM).
- `frontend/`
  - React 19 + Vite 8.
  - `src/services/api.js` — Configuración de `API_BASE_URL` (rutas relativas `/api/...` en producción vía Nginx, o `VITE_API_URL` si se define).
  - `nginx.conf` — Configuración de Nginx para servir la SPA y hacer proxy de `/api/` al backend.
  - `Dockerfile` — Build multi-stage (`node:22-alpine` → `nginx:alpine`).
- `docker-compose.yml` — Orquestación de `db`, `backend` y `frontend` con límites de memoria ajustados para **EC2 de 1 GB de RAM**.

---

## Usuario de prueba por defecto (uso estudiantil)

> **Solo para pruebas internas del ACA.** Al desplegar definitivamente en EC2, cambia la contraseña o deshabilita el seed automático.

El registro público está **deshabilitado** tanto en la interfaz (botón *Sign Up* comentado en `LoginView.jsx`) como en el backend (`POST /api/auth/signup` responde `403 Forbidden`).

Para que los compañeros del equipo puedan probar la aplicación sin crear una cuenta por cada uno, el backend crea automáticamente este usuario al iniciar si no existe en MariaDB:

| Campo | Valor |
| :--- | :--- |
| **Email** | `test@writingapp.com` |
| **Password** | `Test1234` |

### Cómo cambiar o desactivar el usuario de prueba
En el archivo `backend/.env`:
```env
# Desactivar el seed automático (para evitar que se recree si lo borras)
SEED_TEST_USER=false

# O cambiar las credenciales antes del primer arranque
TEST_USER_EMAIL=otro@writingapp.com
TEST_USER_PASSWORD=OtraPasswordSegura
```

---

## Variables de entorno (`backend/.env`)

> **Importante:** el archivo `.env` está ignorado en `.gitignore` para no exponer claves en el repositorio. Cuando clones el repo, pide el archivo `.env` por un canal privado y **pégalo exactamente en:**
> ```text
> ACA_CloudComputing_LuminaWrite/backend/.env
> ```

**No modifiques** `GEMINI_API_KEY` ni `GROQ_API_KEY` (ya vienen configuradas en ese `.env`).

Estos son los **únicos campos** que debes revisar o cambiar según el entorno:

| Variable | En local (Docker o `venv`) | En AWS EC2 |
| :--- | :--- | :--- |
| `DB_HOST` | `127.0.0.1` *(en Docker se sobreescribe automáticamente a `db`)* | `127.0.0.1` *(Docker usa `db` automáticamente)* |
| `DB_PORT` | `3306` | `3306` |
| `DB_NAME` | `lumina_write` | `lumina_write` |
| `DB_USER` | `lumina` | `lumina` |
| `DB_PASSWORD` | Puede dejarse por defecto en local | Cambiar por una contraseña segura |
| `DB_ROOT_PASSWORD` | Opcional (usa el default de Compose) | Recomendado definir una contraseña segura para `root` de MariaDB |
| `JWT_SECRET` | Puede dejarse por defecto en local | Cambiar por una cadena larga y aleatoria |
| `SEED_TEST_USER` | `true` (crea el usuario de prueba) | `false` cuando ya hayas creado tus usuarios |
| `TEST_USER_EMAIL` / `TEST_USER_PASSWORD` | Dejar `test@writingapp.com` / `Test1234` | Cambiar o ignorar si `SEED_TEST_USER=false` |

> Si ejecutas con Docker Compose y cambias `DB_USER`, `DB_PASSWORD` o `DB_NAME` en `backend/.env`, arranca pasando `--env-file ./backend/.env` para que el contenedor de MariaDB también reciba los mismos valores.

---

## Despliegue en AWS EC2 (1 GB de RAM) con Docker Compose

### 1. Security Group de la EC2
Abre únicamente:
- **SSH (`22`)** — recomendado restringirlo a tu IP.
- **HTTP (`80`)** — acceso público a la aplicación.

> **No expongas** los puertos `3306` (MariaDB) ni `8000` (FastAPI): ambos se comunican solo dentro de la red privada de Docker.

### 2. Activar un archivo Swap de 2 GB (OBLIGATORIO antes del build)
En una instancia de 1 GB de RAM (ej. `t2.micro` / `t3.micro`), `npm run build` y `pip install` pueden quedarse sin memoria si no hay swap. Ejecuta esto en la EC2 antes de compilar:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Hacerlo permanente tras reinicios
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Verificar que el swap esté activo
free -h
```

*(Si `fallocate` diera error en algún filesystem, usa `sudo dd if=/dev/zero of=/swapfile bs=1M count=2048`.)*

### 3. Instalar Docker y Docker Compose (Ubuntu)
```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
```
Cierra sesión y vuelve a entrar por SSH para aplicar el grupo `docker`.

### 4. Revisar variables de entorno
El archivo `backend/.env` ya contiene `GEMINI_API_KEY` y `GROQ_API_KEY` (no las modifiques). Antes de levantar en EC2, cambia únicamente `DB_PASSWORD`, `JWT_SECRET` y, cuando quieras retirar el usuario de prueba, `SEED_TEST_USER=false` (ver tabla arriba).

### 5. Construir y levantar los contenedores
```bash
cd ACA_CloudComputing_LuminaWrite
docker compose --env-file ./backend/.env up -d --build
```
Verifica el estado de los servicios y la salud de la API:
```bash
docker compose ps
docker compose logs -f backend
curl http://localhost/api/health
```
Respuesta esperada:
```json
{"status":"ok","model":"gemini-3.5-flash","database":"mariadb","database_connected":true}
```
Luego abre `http://<IP_PUBLICA_DE_TU_EC2>` en el navegador.

---

## Solución de problemas comunes (Local / EC2)

- **Error de autenticación con MariaDB después de cambiar `DB_PASSWORD`, `DB_USER` o `DB_NAME`:**
  MariaDB solo aplica esas variables cuando el volumen `mariadb_data` está vacío (en el primer arranque). Si ya levantaste el stack antes y luego cambiaste la contraseña en `.env`, borra el volumen para reinicializarlo *(esto borra los datos actuales de la BD)*:
  ```bash
  docker compose --env-file ./backend/.env down -v
  docker compose --env-file ./backend/.env up -d --build
  ```
- **El build se congela o falla con `Killed` en EC2:**
  La instancia de 1 GB de RAM se quedó sin memoria. Verifica con `free -h` que el **swap de 2 GB** esté activo antes de ejecutar `docker compose up -d --build`.
- **`502 Bad Gateway` al abrir la app:**
  Espera unos 20–30 segundos tras el primer arranque para que `lumina-mariadb` pase a estado `healthy` y `lumina-backend` cree las tablas. Revisa logs con:
  ```bash
  docker compose ps
  docker compose logs -f backend
  ```
- **Puerto `80` ocupado (`Bind for 0.0.0.0:80 failed`):**
  Detén cualquier otro servicio usando el puerto 80 (ej. `sudo systemctl stop apache2` o `sudo systemctl stop nginx`) o cambia `"80:80"` en `docker-compose.yml`.
- **No carga en el navegador usando la IP pública de EC2:**
  Confirma que el Security Group tenga abierto el puerto **HTTP (`80`)** hacia `0.0.0.0/0` y que uses `http://` (no `https://`).
- **Caracteres raros o `GEMINI_API_KEY` no detectada tras editar `.env` en Windows:**
  Guarda `backend/.env` como **UTF-8 sin BOM** y con saltos de línea LF (`\n`).

---

## Gestión manual de usuarios

Para crear un usuario nuevo (o actualizar la contraseña de uno existente, incluido el usuario de prueba):

```bash
cd ACA_CloudComputing_LuminaWrite
docker compose exec backend python create_user.py usuario@ejemplo.com MiClaveSegura "Nombre Completo"
```

---

## Desarrollo local

### Opción A: Con Docker Compose (recomendado)
Usar Docker en local garantiza el mismo entorno que en EC2 (misma versión de MariaDB, Python, Node y Nginx) y evita el clásico *"en mi equipo funciona"*.

#### 1. Requisitos previos
- **Docker Desktop** (Windows/macOS) o **Docker Engine + Docker Compose plugin** (Linux).

#### 2. Revisar variables de entorno
El archivo `backend/.env` ya tiene las claves de IA configuradas (**no modifiques** `GEMINI_API_KEY` ni `GROQ_API_KEY`). Para pruebas locales con Docker no necesitas cambiar nada más.

#### 3. Levantar todo el stack
```bash
cd ACA_CloudComputing_LuminaWrite
docker compose --env-file ./backend/.env up -d --build
```
Comprueba que los 3 contenedores estén arriba y que la API conecte a MariaDB:
```bash
docker compose ps
curl http://localhost/api/health
```
Respuesta esperada:
```json
{"status":"ok","model":"gemini-3.5-flash","database":"mariadb","database_connected":true}
```

#### 4. Probar la app
1. Abre `http://localhost` en el navegador (puerto `80`).
2. Inicia sesión con:
   - **Email:** `test@writingapp.com`
   - **Password:** `Test1234`
3. Comandos útiles:
   ```bash
   # Ver logs del backend
   docker compose logs -f backend

   # Crear un usuario adicional
   docker compose exec backend python create_user.py companero@ejemplo.com MiClave123 "Nombre"

   # Detener los contenedores (los datos de MariaDB se conservan)
   docker compose down
   ```

---

### Opción B: Sin Docker (alternativa con `venv`)

Si por algún motivo no puedes usar Docker en tu equipo, puedes ejecutar backend y frontend directamente.

#### 1. Requisitos previos
- **Python 3.11+**
- **Node.js 20+** y `npm`
- **MariaDB 10.11+** corriendo en local (puerto `3306`) con una base de datos llamada `lumina_write` (y su usuario/contraseña).
  - *Tip:* si tienes Docker instalado, puedes levantar solo la base de datos con `docker compose up -d db` desde la raíz del proyecto (`ACA_CloudComputing_LuminaWrite/`).

#### 2. Backend (FastAPI)
Se recomienda crear y activar un entorno virtual (`venv`) **antes** de instalar las dependencias para no mezclar paquetes con el Python global del sistema.

```bash
cd ACA_CloudComputing_LuminaWrite/backend
```

1. **Crear y activar el entorno virtual (`venv`):**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
     *(Si PowerShell bloquea la ejecución de scripts, ejecuta primero `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.)*
   - **Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

2. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Revisar variables de entorno:**
   - En `backend/.env` **no modifiques** `GEMINI_API_KEY` ni `GROQ_API_KEY`.
   - Solo verifica que `DB_HOST=127.0.0.1`, `DB_PORT=3306`, `DB_USER`, `DB_PASSWORD` y `DB_NAME` coincidan con tu MariaDB local.

4. **Iniciar el servidor:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```
   Al arrancar se crean automáticamente las tablas en MariaDB y el usuario de prueba (`test@writingapp.com` / `Test1234`). Puedes verificarlo en `http://localhost:8000/api/health`.

#### 3. Frontend (React + Vite)
En **otra terminal** (dejando el backend corriendo):

```bash
cd ACA_CloudComputing_LuminaWrite/frontend
npm install
npm run dev
```

En modo desarrollo (`npm run dev`), el frontend apunta automáticamente a `http://localhost:8000` (o al valor de `VITE_API_URL` si lo defines).

#### 4. Probar la app
1. Abre `http://localhost:5173` en el navegador.
2. Inicia sesión con:
   - **Email:** `test@writingapp.com`
   - **Password:** `Test1234`
3. (Opcional) Para crear un usuario adicional desde la terminal con el `venv` activo:
   ```bash
   python create_user.py companero@ejemplo.com MiClave123 "Nombre"
   ```
