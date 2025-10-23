# 🧠 RAG Error Knowledge Base

Servicio básico que permite **registrar errores y sus soluciones** en una base vectorial (**Qdrant**)  
y luego consultar los **errores más similares** usando **búsqueda semántica con OpenAI embeddings** (sin análisis LLM).

---


## 🧩 Endpoints principales

### 📥 1. Insertar un nuevo error
Registra un error con sus detalles, genera el embedding y lo guarda en Qdrant.

**Endpoint:** `POST /insert`

**Ejemplo cURL:**
```bash
curl -X POST http://localhost:8000/insert   -H "Content-Type: application/json"   -d '{
    "title": "Login devuelve 421",
    "solution": "El token mapeado no era el correcto. Generar uno nuevo en cada despliegue.",
    "application": "auth-service",
    "endpoint": "/api/v1/login",
    "severity": "high",
    "tags": ["login", "token", "deploy"],
    "notes": "Error detectado en entorno de staging"
  }'
```

**Respuesta esperada:**
```json
{
  "status": "ok",
  "id": "a3c94af7-bf8e-4b9b-b9e3-3db0be3b8e0a"
}
```

---

### 🔍 2. Buscar errores similares
Consulta por texto o título y devuelve los **3 errores más similares** con su solución.

**Endpoint:** `POST /query`

**Ejemplo cURL:**
```bash
curl -X POST http://localhost:8000/query   -H "Content-Type: application/json"   -d '{
    "title": "Error 421 en login",
    "description": "Durante el despliegue el endpoint de login devuelve 421"
  }'
```

**Respuesta esperada:**
```json
[
  {
    "id": "a3c94af7-bf8e-4b9b-b9e3-3db0be3b8e0a",
    "title": "Login devuelve 421",
    "solution": "El token mapeado no era el correcto. Generar uno nuevo en cada despliegue.",
    "application": "auth-service",
    "date": "2025-10-23T01:00:00",
    "endpoint": "/api/v1/login",
    "severity": "high",
    "tags": ["login", "token", "deploy"],
    "notes": "Error detectado en entorno de staging",
    "score": 0.8975
  }
]
```

---

## 🧱 Campos admitidos en `/insert`

| Campo        | Tipo        | Descripción |
|---------------|-------------|-------------|
| `title`       | string      | Breve resumen del error |
| `solution`    | string      | Detalle de cómo se resolvió |
| `application` | string      | Nombre del servicio o módulo |
| `endpoint`    | string      | (Opcional) endpoint afectado |
| `date`        | datetime    | (Opcional) se asigna automáticamente |
| `severity`    | string      | (Opcional) nivel de severidad: low, medium, high |
| `tags`        | [string]    | (Opcional) etiquetas |
| `notes`       | string      | (Opcional) notas adicionales |

---

## 🧩 Flujo de uso

1. Registrar cada error resuelto en `/insert`.
2. Consultar cuando ocurra un nuevo error con `/query`.
3. El sistema devuelve los errores más similares según embeddings.


