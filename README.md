# 🧠 RAG Error Knowledge Base

Servicio básico que permite **registrar errores y sus soluciones** en una base vectorial (**Qdrant**)  
y luego consultar los **errores más similares** usando **búsqueda semántica con OpenAI embeddings** (sin análisis LLM).

---

## 🚀 Requisitos

- Python 3.10+
- Servidor de Qdrant en ejecución (`http://localhost:6333`)
- Clave de API de OpenAI (`OPENAI_API_KEY`)

---

## ⚙️ Instalación

1. Clona el repositorio y entra en la carpeta del proyecto:
   ```bash
   git clone https://github.com/JeffersonRiobueno/wp_update_AI.git
   cd rag_errors_service
