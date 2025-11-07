# File: app/services/transcription_service.py

import time
from app.db.supabase_client import supabase
import os
from faster_whisper import WhisperModel

# Load model once on startup (e.g., "small" or "base")
print("[TranscriptionAgent]: Loading Whisper model 'small'...")
whisper_model = WhisperModel("small", device="cpu", compute_type="int8")
print("[TranscriptionAgent]: Whisper model loaded.")


def transcribe_media(media_file_id: str, storage_path: str) -> dict:
    """
    Downloads a file from Supabase Storage and transcribes it.
    """
    print(f"[TranscriptionAgent]: Received job for {media_file_id} at {storage_path}")
    
    # 1. Download file from Supabase
    local_file_path = f"temp_video_{media_file_id}.mp4" # Unique temp file
    try:
        with open(local_file_path, 'wb') as f:
            # Assumes your bucket is named "media"
            res = supabase.storage.from_("media").download(storage_path)
            f.write(res)
        print(f"[TranscriptionAgent]: File downloaded to {local_file_path}")
    except Exception as e:
        print(f"[TranscriptionAgent]: ERROR downloading file: {e}")
        raise e
    
    # 2. Run actual transcription
    print("[TranscriptionAgent]: Transcribing (this may take a while)...")
    segments, info = whisper_model.transcribe(local_file_path, beam_size=5)
    
    full_text = ""
    segment_list = []
    for segment in segments:
        full_text += segment.text + " "
        segment_list.append({"start": segment.start, "end": segment.end, "text": segment.text})
    
    print(f"[TranscriptionAgent]: Transcription complete. Language: {info.language}")
    
    # 3. Clean up the local file
    try:
        os.remove(local_file_path)
        print(f"[TranscriptionAgent]: Cleaned up temp file {local_file_path}")
    except Exception as e:
        print(f"[TranscriptionAgent]: ERROR cleaning up file: {e}")
    
    return {
        "full_text": full_text.strip(),
        "language": info.language,
        "segments": segment_list
    }