from fastapi import APIRouter, HTTPException
from app.schemas.media import IngestRequest, IngestResponse
from app.tasks.processing_tasks import run_processing_pipeline

# This is the line that was missing before
router = APIRouter()

@router.post("/ingest", response_model=IngestResponse)
def start_ingestion(request: IngestRequest):
    """
    Receives a file ID and path, and schedules the processing
    pipeline to run in the background via Celery.
    """
    try:
        task = run_processing_pipeline.delay(
            media_file_id=request.media_file_id, 
            storage_path=request.storage_path
        )
        
        return IngestResponse(
            message="Processing job accepted",
            job_id=str(task.id),
            file_id=request.media_file_id
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))