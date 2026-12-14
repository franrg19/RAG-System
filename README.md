# Inteligencia de negocio para la recepción de una clínica

**Convierte los documentos internos en respuestas inmediatas, y cada pregunta en información para gestionar mejor.**

Tarifas, agendas, aseguradoras, preparación de pruebas, normas internas: lo que recepción necesita
está repartido en archivos Word, PDF y notas. Esta aplicación lo reúne en un solo sitio, responde en
lenguaje natural citando la fuente y registra qué se pregunta, qué no se sabe contestar y qué
respuestas no sirven.

## Qué aporta al negocio

| Problema | Qué ofrece la aplicación |
|---|---|
| Buscar un dato con el paciente al teléfono lleva tiempo | Una respuesta en segundos, con las cifras y condiciones aplicables |
| Cada persona responde de una forma | Una única fuente de información para todo el equipo |
| No se sabe si un dato está al día | Cada respuesta muestra el documento y su fecha de actualización |
| El conocimiento depende de quien lleva más tiempo | Queda en documentos que cualquiera puede consultar |
| Nadie sabe qué información falta | Una lista de preguntas sin respuesta, con las veces que se repiten |

## Del dato a la decisión

```mermaid
flowchart LR
    A[Documentos internos] --> B[Base de conocimiento]
    B --> C[Respuesta con fuente]
    C --> D[Registro de preguntas y valoraciones]
    D --> E[Carencias y errores detectados]
    E -->|Dirección actualiza los documentos| A
```

El panel de administración ya muestra dos informes:

- **Preguntas sin respuesta:** qué falta por documentar, agrupado por pregunta y especialidad, con
  el número de veces y la última fecha.
- **Feedback:** respuestas marcadas como «No útil», con la fuente usada, para localizar documentos
  incorrectos, confusos o anticuados.

### Indicadores disponibles

Estos indicadores aún no tienen pantalla propia, pero los datos ya se registran y se pueden consultar
en PostgreSQL o conectar a una herramienta de BI.

| Indicador | Qué decisión ayuda a tomar |
|---|---|
| Preguntas por especialidad y mes | Dónde se concentra la demanda de información |
| Porcentaje sin respuesta | Qué especialidad necesita mejor documentación |
| Porcentaje de respuestas no útiles | Qué contenidos hay que corregir |
| Documentos más citados | Cuáles conviene mantener siempre al día |
| Consultas clínicas derivadas | Cuántas dudas de recepción corresponden a enfermería |

Ejemplo: actividad y calidad por mes y especialidad.

```sql
SELECT to_char(c.creada_en, 'YYYY-MM')                                      AS mes,
       coalesce(e.nombre, 'Todas')                                          AS especialidad,
       count(*)                                                             AS preguntas,
       round(100.0 * avg((c.tipo = 'sin_informacion')::int), 1)             AS pct_sin_respuesta,
       round(100.0 * count(*) FILTER (WHERE f.valor = -1)
             / nullif(count(f.valor), 0), 1)                                AS pct_no_util_sobre_valoradas
FROM consultas c
LEFT JOIN especialidades e ON e.id = c.especialidad_id
LEFT JOIN feedback f ON f.consulta_id = c.id
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
```

«Todas» reúne las preguntas hechas sin elegir una especialidad.

## Por qué se puede confiar en las respuestas

- **Solo usa los documentos de la clínica.** Si el dato no está, lo dice e indica a quién consultar.
- **Comprueba las cifras.** Se descarta una respuesta con cifras que no aparecen en sus fuentes.
- **No mezcla especialidades.** Si la pregunta es ambigua, ofrece las opciones por separado.
- **No da consejo médico.** Las dudas clínicas se derivan.

El sistema se evalúa con 32 preguntas de recepción, incluidos intentos de llevarlo a error. En la última
evaluación, con los documentos ficticios de ejemplo, acertó las 32, con una mediana de 2,1 segundos.
Los resultados con documentos reales dependerán de su calidad.

## Privacidad y seguridad

**La aplicación es para información del negocio, nunca para datos de pacientes.**

- Un filtro bloquea las preguntas con DNI/NIE, teléfonos, emails y otros números identificativos antes de
  enviarlas a la IA. **No reconoce nombres de personas**: el equipo debe saber que no puede escribirlos.
- Se rechazan los documentos que contienen un DNI o NIE.
- Las preguntas y los fragmentos necesarios se envían a través de OpenRouter solo a proveedores que no
  conservan los datos ni los usan para entrenar. Pueden estar fuera de la UE.
- Acceso con usuario y contraseña, y dos roles: recepción y administración.
- El registro guarda quién hizo cada pregunta. Conviene informar al equipo y usarlo para mejorar los
  documentos, no para evaluar a personas.

## Funciones

**Recepción:** chat en lenguaje natural, filtro por especialidad, fuente de cada respuesta, copiar y
valoración «Útil / No útil».

**Administración:** documentos (PDF, Word, Markdown y TXT), especialidades, usuarios, preguntas sin
respuesta y feedback.

## Estado del proyecto

La aplicación funciona en un entorno de desarrollo. Falta la puesta en marcha en producción: instalación
completa con Docker, HTTPS, copias de seguridad y borrado automático de preguntas antiguas.

Posibles mejoras, aún sin desarrollar: panel visual de indicadores, exportación de informes y acceso por
departamentos.

## Tecnología

| Parte | Herramientas |
|---|---|
| Web | React, Vite, Tailwind CSS |
| API | Python, FastAPI, SQLAlchemy, Alembic |
| Datos | PostgreSQL con pgvector |
| Búsqueda | Híbrida: por significado y por texto, combinadas con RRF |
| IA | Modelos configurables a través de OpenRouter |

## Instalación para desarrollo (Windows)

Requisitos: Docker Desktop, Python 3.12, Node 24 y una clave de OpenRouter.

1. Copia `.env.example` como `.env` y rellena los valores. No lo compartas nunca.
2. Arranca la base de datos desde la raíz: `docker compose up -d --wait`
3. Prepara el backend:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head
```

4. Prepara la web, desde la raíz: `cd frontend` y `npm install`

Para trabajar hacen falta dos terminales: la API (`uvicorn app.main:app --reload`, desde `backend` y con
el entorno activado) y la web (`npm run dev`, desde `frontend`). Después, abre http://localhost:5173 y
entra con el administrador inicial definido en `.env`.

### Comandos

Desde `backend` y con el entorno activado:

| Comando | Qué hace |
|---|---|
| `python -m scripts.comprobar_openrouter` | Comprueba la clave, los modelos y el filtro de privacidad |
| `python -m scripts.cargar_ejemplos` | Carga los documentos ficticios |
| `python -m scripts.reindexar` | Reindexa todo (`--estado` solo informa) |
| `python -m scripts.evaluar` | Pasa las 32 preguntas por el sistema real; necesita los documentos de ejemplo (`--modelo X` prueba otro modelo) |
| `python -m scripts.resetear_password USUARIO` | Último recurso si ningún administrador puede entrar |
| `pytest` | Ejecuta los tests en la base de datos `clinica_test` |
| `uvicorn app.main:app --reload` | Arranca la API; pruébala en http://127.0.0.1:8000/docs |
