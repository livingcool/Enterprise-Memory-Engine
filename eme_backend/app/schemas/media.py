from pydantic import BaseModel
from typing import Optional

class IngestRequest(BaseModel):
    media_file_id: str
    storage_path: str # The path to the file in Supabase Storage

class IngestResponse(BaseModel):
    message: str
    job_id: str
    file_id: str