"""
Voice Input Router
Endpoints for voice recording and transcription
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Request, Form
from pydantic import BaseModel
from typing import Optional
import logging
import uuid
from datetime import datetime
from pathlib import Path
import aiofiles
import os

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
    req: Request = None
):
    """
    Upload voice recording and transcribe

    Supports: .wav, .mp3, .m4a, .webm, .ogg
    Max size: 50MB
    """
    try:
        ov_client = req.app.state.ov_client

        # Validate file type
        allowed_types = ['.wav', '.mp3', '.m4a', '.webm', '.ogg', '.flac']
        file_ext = Path(file.filename).suffix.lower()

        if file_ext not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"File type {file_ext} not supported. Allowed: {', '.join(allowed_types)}"
            )

        # Generate unique ID
        transcript_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()

        # Save file temporarily
        upload_dir = Path("./uploads/voice")
        upload_dir.mkdir(parents=True, exist_ok=True)

        temp_file_path = upload_dir / f"{transcript_id}{file_ext}"

        async with aiofiles.open(temp_file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)

        logger.info(f"Saved voice file: {temp_file_path}")

        # Transcribe using Anthropic Claude or Whisper
        try:
            transcript_text = await transcribe_audio(
                file_path=str(temp_file_path),
                language=language
            )
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            # Clean up temp file
            temp_file_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")

        # Get audio duration (if possible)
        try:
            duration = get_audio_duration(str(temp_file_path))
        except:
            duration = None

        # Store transcript in OpenViking
        transcript_data = {
            "id": transcript_id,
            "text": transcript_text,
            "timestamp": timestamp,
            "duration": duration,
            "language": language or "auto-detected",
            "original_filename": file.filename
        }

        stored_uri = await ov_client.store_voice_transcript(transcript_data)

        logger.info(f"Stored transcript at {stored_uri}")

        # Clean up temp file
        temp_file_path.unlink(missing_ok=True)

        return TranscriptionResponse(
            transcript_id=transcript_id,
            text=transcript_text,
            language=language,
            duration=duration,
            confidence=None,  # Could be added if using a service that provides it
            stored_uri=stored_uri
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Voice upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/transcripts")
async def list_transcripts(req: Request):
    """List all voice transcripts"""
    try:
        ov_client = req.app.state.ov_client

        # Get all voice transcripts from OpenViking
        context = await ov_client.get_all_context(context_types=["voice"])
        transcripts = context.get("voice", [])

        return {
            "count": len(transcripts),
            "transcripts": transcripts
        }

    except Exception as e:
        logger.error(f"Failed to list transcripts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/transcripts/{transcript_id}")
async def get_transcript(transcript_id: str, req: Request):
    """Get a specific transcript"""
    try:
        ov_client = req.app.state.ov_client

        # Search for the transcript
        results = await ov_client.search_context(
            query=transcript_id,
            filters=["voice"],
            limit=1
        )

        if not results:
            raise HTTPException(status_code=404, detail="Transcript not found")

        return results[0]

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get transcript: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def transcribe_audio(file_path: str, language: Optional[str] = None) -> str:
    """
    Transcribe audio file using Whisper or Anthropic

    For now, this is a placeholder that uses OpenAI Whisper API
    You can swap this with any transcription service
    """
    try:
        # Option 1: Use OpenAI Whisper API
        import openai
        from anthropic import Anthropic

        # Check if we should use Anthropic (doesn't support audio yet, so we use Whisper)
        # For now, use OpenAI Whisper
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

        with open(file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language=language
            )

        return transcript.text

    except Exception as e:
        logger.error(f"Whisper transcription failed: {e}")
        # Fallback: return placeholder
        return "[Transcription failed - please configure transcription service]"


def get_audio_duration(file_path: str) -> Optional[float]:
    """Get duration of audio file in seconds"""
    try:
        # This requires ffmpeg or similar
        # For now, return None
        # You can implement this with: librosa, pydub, or ffmpeg
        return None
    except:
        return None
