# Base de conocimiento de la clínica

## Desarrollo (Windows)

Requisitos: Docker Desktop, Python 3.12 y Node 24.

1. Copia `.env.example` como `.env` y rellena los valores.
2. Arranca la base de datos desde la raíz: `docker compose up -d --wait`
3. Prepara el backend:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head
```

4. Prepara la web: `cd frontend` y `npm install`

Para trabajar hacen falta dos terminales: la API (`uvicorn app.main:app --reload`, desde `backend`)
y la web (`npm run dev`, desde `frontend`). Después, abre http://localhost:5173

Comandos, desde `backend` y con el entorno activado:

| Comando | Qué hace |
|---|---|
| `python -m scripts.comprobar_openrouter` | Comprueba la clave, los modelos y el filtro de privacidad |
| `python -m scripts.cargar_ejemplos` | Carga los documentos ficticios |
| `python -m scripts.reindexar` | Reindexa todo (`--estado` solo informa) |
| `python -m scripts.evaluar` | Pasa 32 preguntas de recepción por el sistema real; necesita los documentos de ejemplo (`--modelo X` prueba otro modelo) |
| `python -m scripts.resetear_password USUARIO` | Último recurso si ningún administrador puede entrar |
| `pytest` | Ejecuta los tests en la base de datos `clinica_test` |
| `uvicorn app.main:app --reload` | Arranca la API; pruébala en http://127.0.0.1:8000/docs |
