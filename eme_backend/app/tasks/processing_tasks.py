from app.tasks.celery_app import celery_app
from app.db.supabase_client import supabase
from app.services.transcription_service import transcribe_media
from app.services.analysis_service import analyze_transcript
from app.services.memory_service import embed_and_store

@celery_app.task(name="tasks.run_processing_pipeline", bind=True)
def run_processing_pipeline(self, media_file_id: str, storage_path: str):
    """
    This is the full agentic chain, run as a single background task.
    """
    task_id = self.request.id
    print(f"[Job {task_id}]: STARTING pipeline for {media_file_id}")
    
    try:
        # Update status in DB
        supabase.table("media_files").update(
            {"status": "TRANSCRIBING", "job_id": str(task_id)}
        ).eq("id", media_file_id).execute()
        
        # Agent 1: Transcription
        transcript_data = transcribe_media(media_file_id, storage_path)
        
        # Update status
        supabase.table("media_files").update({"status": "ANALYZING"}).eq("id", media_file_id).execute()
        
        # Agent 2: Analysis
        analysis_data = analyze_transcript(transcript_data['full_text'])
                
        # Agent 3: Memory (Embedding & Storing)
        embed_and_store(media_file_id, transcript_data, analysis_data)
        
        # Final status update
        supabase.table("media_files").update({"status": "COMPLETED"}).eq("id", media_file_id).execute()
        
        print(f"[Job {task_id}]: COMPLETED pipeline for {media_file_id}")
        return {"status": "success", "file_id": media_file_id}

    except Exception as e:
        print(f"[Job {task_id}]: FAILED pipeline for {media_file_id}. Error: {e}")
        supabase.table("media_files").update(
            {"status": "FAILED", "error_message": str(e)}
        ).eq("id", media_file_id).execute()
        return {"status": "failed", "error": str(e)}