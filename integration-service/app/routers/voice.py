"""
Voice Input Router
Endpoints for voice recording and transcription.

Every route requires a valid Supabase JWT. Transcripts are stored in the
caller's OpenViking namespace.
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from pydantic import BaseModel
from typing import Optional
import logging
import uuid
from datetime import datetime
from pathlib import Path
import aiofiles
import os

from app.security import AuthedUser, require_user
from app.services import supabase_client
from app.services.openviking_client import OpenVikingClient

logger = logging.getLogger(__name__)

router = APIRouter()


class TranscriptionResponse(BaseModel):
    """Response from voice transcription"""
    transcript_id: str
    text: str
    language: Optional[str] = None
    duration: Optional[float] = None
    confidence: Optional[float] = None
    stored_uri: str


@router.post("/upload", response_model=TranscriptionResponse)
async def upload_voice(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    user: AuthedUser = Depends(require_user),
):
    """
    Upload voice recording and transcribe into the caller's namespace.

    Supports: .wav, .mp3, .m4a, .webm, .ogg, .flac
    """
    if not supabase_client.get_openviking_key(user.id):
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )
    ov_client = OpenVikingClient.for_user(user.id)

    try:
        allowed_types = ['.wav', '.mp3', '.m4a', '.webm', '.ogg', '.flac']
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"File type {file_ext} not supported. Allowed: {', '.join(allowed_types)}",
            )

        transcript_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()

        # Save file temporarily under a per-user dir.
        upload_dir = Path("./uploads/voice") / user.id
        upload_dir.mkdir(parents=True, exist_ok=True)
        temp_file_path = upload_dir / f"{transcript_id}{file_ext}"

        async with aiofiles.open(temp_file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
        logger.info(f"Saved voice file: {temp_file_path}")

        try:
            transcript_text = await transcribe_audio(
                file_path=str(temp_file_path), language=language
            )
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            temp_file_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")

        try:
            duration = get_audio_duration(str(temp_file_path))
        except Exception:
            duration = None

        transcript_data = {
            "id": transcript_id,
            "text": transcript_text,
            "timestamp": timestamp,
            "duration": duration,
            "language": language or "auto-detected",
            "original_filename": file.filename,
        }
        stored_uri = await ov_client.store_voice_transcript(transcript_data)
        logger.info(f"Stored transcript at {stored_uri}")

        temp_file_path.unlink(missing_ok=True)

        return TranscriptionResponse(
            transcript_id=transcript_id,
            text=transcript_text,
            language=language,
            duration=duration,
            confidence=None,
            stored_uri=stored_uri,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Voice upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/transcripts")
async def list_transcripts(user: AuthedUser = Depends(require_user)):
    """List the caller's voice transcripts."""
    if not supabase_client.get_openviking_key(user.id):
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )
    ov_client = OpenVikingClient.for_user(user.id)
    context = await ov_client.get_all_context(context_types=["voice"])
    transcripts = context.get("voice", [])
    return {"count": len(transcripts), "transcripts": transcripts}


async def transcribe_audio(file_path: str, language: Optional[str] = None) -> str:
    """Transcribe an audio file using OpenAI Whisper."""
    try:
        import openai

        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        with open(file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1", file=audio_file, language=language
            )
        return transcript.text
    except Exception as e:
        logger.error(f"Whisper transcription failed: {e}")
        return "[Transcription failed - please configure transcription service]"


def get_audio_duration(file_path: str) -> Optional[float]:
    """Get duration of audio file in seconds (not yet implemented)."""
    return None
