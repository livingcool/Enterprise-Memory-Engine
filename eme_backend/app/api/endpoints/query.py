from fastapi import APIRouter, Depends, HTTPException
from app.schemas.query import QueryRequest, QueryResponse
from app.services.rag_service import rag_service

# This is the line that was missing before
router = APIRouter()

@router.post("/query", response_model=QueryResponse)
def handle_query(request: QueryRequest):
    """
    Receives a user question, passes it to the RAG service,
    and returns a synthesized answer with sources.
    """
    try:
        result = rag_service.query(request)
        return result
    
    except Exception as e:
        print(f"Error in /query endpoint: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")