from contextlib import asynccontextmanager
import os
import sys
from pathlib import Path
from fastapi import Body, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

os.environ.setdefault("PORTAL_BACKEND_PORT", "8003")
ROOT_BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(ROOT_BACKEND))

from app.database import SessionLocal
from app.main import _ensure_schema_current
from app.routers import admin, auth, chatbot, customer, restaurant
from app.seed import seed_database
from app.websocket_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_schema_current()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(title="Customer Pre-Order & AI Chatbot Backend — Thamizhan Ooru Virundhu", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(restaurant.router)
app.include_router(customer.router)
app.include_router(chatbot.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "portal": "customer", "port": 8003}


@app.post("/internal/broadcast")
async def internal_broadcast(payload: dict = Body(...)):
    await ws_manager.broadcast_local(payload["event"], payload.get("data", {}), payload.get("channels"))
    return {"ok": True}


@app.websocket("/ws/{channel}")
async def ws_endpoint(websocket: WebSocket, channel: str):
    await ws_manager.connect(websocket, channel)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, channel)
    except Exception:
        ws_manager.disconnect(websocket, channel)
