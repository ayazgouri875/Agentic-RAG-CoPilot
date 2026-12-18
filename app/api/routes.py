from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, Header
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.rag.workflow import ask
from app.rag.vectorstore import add_documents 
from app.services.ingestion import load_file, chunk_documents, SUPPORTED
from app.services.audit import (
    write_audit,
    save_chat_turn,
    list_chat_sessions,
    get_chat_messages,
    delete_chat_session,
)

router = APIRouter(prefix="/api")
settings = get_settings()

class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=3000)
    session_id: str | None = None


@router.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


@router.post("/chat")
def chat(payload: ChatRequest):
    try:
        history = get_chat_messages(payload.session_id)[-6:] if payload.session_id else None
        result = ask(payload.question, history=history)
        write_audit(payload.question, result["source_used"], result.get("trace", []))
        if payload.session_id:
            save_chat_turn(
                payload.session_id,
                payload.question,
                result["answer"],
                result["source_used"],
                result.get("trace", []),
                result.get("citations", []),
            )

        return {
            "answer": result["answer"],
            "source_used": result["source_used"],
            "trace": result.get("trace", []),
            "citations": result.get("citations", []),
            "rewritten_query": result.get("current_query", payload.question),

        }

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc



@router.get("/chats")
def get_chats():
    return {"sessions": list_chat_sessions()}


@router.get("/chats/{session_id}")
def get_chat(session_id: str):
    return {"session_id": session_id, "messages": get_chat_messages(session_id)}


@router.delete("/chats/{session_id}")
def remove_chat(session_id: str):
    delete_chat_session(session_id)
    return {"status": "deleted", "session_id": session_id}


@router.post("/ingest")
async def ingest(file: UploadFile = File(...), x_admin_key: str = Header(default="")):
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(status_code=400, detail=f"Supported: {', '.join(sorted(SUPPORTED))}")
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / Path(file.filename).name
    dest.write_bytes(await file.read())
    docs = load_file(dest)
    chunks = chunk_documents(docs)
    ids = add_documents(chunks)
    return {"message": "Document indexed", "file": dest.name, "chunks": len(chunks), "ids_created": len(ids)}
