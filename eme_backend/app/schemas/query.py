from pydantic import BaseModel
from typing import List, Optional

class SourceNode(BaseModel):
    file_name: str
    timestamp: Optional[str] = None
    content_chunk: str

class QueryRequest(BaseModel):
    query_text: str
    user_id: Optional[str] = None

class QueryResponse(BaseModel):
    answer: str
    sources: List[SourceNode]