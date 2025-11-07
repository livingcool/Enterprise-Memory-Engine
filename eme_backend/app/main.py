# File: app/main.py

from fastapi import FastAPI
from app.api.api_router import api_router
from app.core.config import settings
from fastapi.middleware.cors import CORSMiddleware  # <-- 1. ADD THIS IMPORT

app = FastAPI(
    title="Enterprise Memory Engine (EME) API",
    description="The brain for Enterprise Knowledge Continuity."
)

# --- 2. ADD THIS ENTIRE BLOCK ---
# This tells the backend to allow requests from your frontend
origins = [
    "http://localhost:3000", # The address of your Next.js app
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins, # Allow the origins
    allow_credentials=True,
    allow_methods=["*"],    # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],    # Allow all headers
)
# --- END OF NEW BLOCK ---

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {
        "message": "EME API is running.",
        "llm": settings.LLM_NAME,
        "embedding_model": settings.EMBEDDING_MODEL_NAME
    }