from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, flows, ingest, routes
from app.config import get_settings

settings = get_settings()

app = FastAPI(title="Codebase RAG API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes.router)
app.include_router(flows.router)
app.include_router(ingest.router)
app.include_router(chat.router)
