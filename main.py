import os
import uuid
from dotenv import load_dotenv
from typing import Optional, List
from datetime import datetime

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document   
from langchain_qdrant import Qdrant
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

load_dotenv()

# ------------- Config -------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise RuntimeError("Set OPENAI_API_KEY environment variable")

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", None)
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "errors")

# Embedding model (OpenAI)
EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
# -------------------------------

# ------------- Pydantic models -------------
class InsertPayload(BaseModel):
    title: str = Field(..., example="Login devuelve 421")
    solution: str = Field(..., example="Token mapeado incorrecto: regenerar token en despliegue")
    application: str = Field(..., example="auth-service")
    date: Optional[datetime] = Field(default_factory=datetime.utcnow)
    endpoint: Optional[str] = Field(None, example="/api/v1/login")
    severity: Optional[str] = Field("medium", example="high")
    tags: Optional[List[str]] = Field(default_factory=list)
    notes: Optional[str] = Field(None, example="Sucedió durante despliegue en staging")

class QueryPayload(BaseModel):
    title: Optional[str] = Field(None, example="Login 421")
    description: Optional[str] = Field(None, example="Durante deploy al login devuelve 421, token?")

class SimilarItem(BaseModel):
    id: str
    title: str
    solution: str
    application: Optional[str]
    date: Optional[datetime]
    endpoint: Optional[str]
    severity: Optional[str]
    tags: List[str]
    notes: Optional[str]
    score: Optional[float]  # similarity score (si está disponible)

# ------------- Inicialización -------------
app = FastAPI(title="RAG Errors Service", version="0.1")

# Init embeddings
embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)

# Init Qdrant client
qdrant_client = QdrantClient(url=QDRANT_URL, prefer_grpc=False, api_key=QDRANT_API_KEY)

# Ensure collection exists. For OpenAI text-embedding-3-small dim = 1536? (model dependent)
# We'll ask embeddings to produce a vector once to get dim, but safer: create collection lazily later.
# For now, try to create collection with vector_size inferred from embedding of a dummy string.
_dummy_vec = embeddings.embed_query("test")
VECTOR_SIZE = len(_dummy_vec)

# Create collection if not exists
try:
    qdrant_client.get_collection(QDRANT_COLLECTION)
except Exception:
    # create collection
    qdrant_client.recreate_collection(
        collection_name=QDRANT_COLLECTION,
        vectors_config=qmodels.VectorParams(size=VECTOR_SIZE, distance=qmodels.Distance.COSINE),
    )

# Wrap with LangChain Qdrant vectorstore for convenience
vectorstore = Qdrant(client=qdrant_client, collection_name=QDRANT_COLLECTION, embeddings=embeddings)

# ------------- Helpers -------------
def build_text_for_embedding(title: str, solution: str, application: str, endpoint: Optional[str], notes: Optional[str]) -> str:
    """
    Construye el texto a indexar para el embedding.
    Puedes ajustar la plantilla para enfatizar ciertos campos (title, endpoint, etc).
    """
    parts = [
        f"Título: {title}",
        f"Aplicación: {application}",
    ]
    if endpoint:
        parts.append(f"Endpoint: {endpoint}")
    parts.append(f"Solución: {solution}")
    if notes:
        parts.append(f"Notas: {notes}")
    return "\n".join(parts)

# ------------- Endpoints -------------
@app.post("/insert", response_model=dict)
def insert_error(payload: InsertPayload):
    """
    Inserta un registro en Qdrant (vector + metadata).
    Devuelve id del registro.
    """
    try:
        record_id = str(uuid.uuid4())
        text = build_text_for_embedding(payload.title, payload.solution, payload.application, payload.endpoint, payload.notes)

        doc = Document(page_content=text, metadata={
            "id": record_id,
            "title": payload.title,
            "solution": payload.solution,
            "application": payload.application,
            "date": payload.date.isoformat() if payload.date else None,
            "endpoint": payload.endpoint,
            "severity": payload.severity,
            "tags": payload.tags,
            "notes": payload.notes,
        })

        # add_documents -> uses embeddings under the hood
        vectorstore.add_documents([doc], ids=[record_id])

        return {"status": "ok", "id": record_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query", response_model=List[SimilarItem])
def query_similar(payload: QueryPayload):
    """
    Dado un título y/o descripción busca los top 3 más similares y devuelve
    únicamente los metadatos y la solución (sin análisis).
    """
    try:
        if not payload.title and not payload.description:
            raise HTTPException(status_code=400, detail="Proporciona 'title' o 'description' en el body")

        # construir texto de consulta
        query_text = ""
        if payload.title:
            query_text += f"Título: {payload.title}\n"
        if payload.description:
            query_text += f"Descripción: {payload.description}\n"

        # Usamos similarity_search_with_score para obtener scores si están disponibles
        results = vectorstore.similarity_search_with_score(query_text, k=3)

        response_items: List[SimilarItem] = []
        for doc, score in results:
            md = doc.metadata or {}
            item = SimilarItem(
                id=md.get("id") or "",
                title=md.get("title") or "",
                solution=md.get("solution") or "",
                application=md.get("application"),
                date=datetime.fromisoformat(md["date"]) if md.get("date") else None,
                endpoint=md.get("endpoint"),
                severity=md.get("severity"),
                tags=md.get("tags") or [],
                notes=md.get("notes"),
                score=float(score) if score is not None else None,
            )
            response_items.append(item)

        return response_items

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Simple health
@app.get("/health")
def health():
    return {"status": "ok", "qdrant_collection": QDRANT_COLLECTION}

# ------------- Run (if executed directly) -------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("rag_errors_service:app", host="0.0.0.0", port=8000, reload=False)
