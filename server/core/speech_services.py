"""
Google Cloud Speech-to-Text and Text-to-Speech services
"""

import logging
import asyncio
from typing import Optional, AsyncGenerator
from google.cloud import speech_v1 as speech
from google.cloud import texttospeech

logger = logging.getLogger(__name__)

class SpeechToTextService:
    """Google Cloud Speech-to-Text service wrapper"""
    
    def __init__(self):
        self.client = speech.SpeechClient()

    async def transcribe_audio(self, audio_data: bytes, sample_rate: int = 24000) -> Optional[str]:
        """Transcribe audio data to text"""
        try:
            # Configure recognition
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=sample_rate,
                language_code="fr-FR",  # French as primary, you can make this configurable
                alternative_language_codes=["en-US"],  # English as fallback
                enable_automatic_punctuation=True,
                enable_word_time_offsets=False,
                model="latest_long"  # Better for conversational speech
            )
            
            audio = speech.RecognitionAudio(content=audio_data)
            
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.recognize(config=config, audio=audio)
            )
            
            if response.results:
                # Get the most confident result
                result = response.results[0]
                if result.alternatives:
                    transcript = result.alternatives[0].transcript
                    logger.info(f"Transcribed audio: {transcript}")
                    return transcript.strip()
                    
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            
        return None
        

class TextToSpeechService:
    """Google Cloud Text-to-Speech service wrapper"""
    
    def __init__(self):
        self.client = texttospeech.TextToSpeechClient()
        
    async def synthesize_speech(self, text: str, voice_name: str = "fr-FR-Neural2-A", 
                              language_code: str = "fr-FR") -> Optional[bytes]:
        """Convert text to speech audio"""
        try:
            # Configure synthesis input
            synthesis_input = texttospeech.SynthesisInput(text=text)
            
            # Configure voice
            voice = texttospeech.VoiceSelectionParams(
                language_code=language_code,
                name=voice_name,
                ssml_gender=texttospeech.SsmlVoiceGender.FEMALE
            )
            
            # Configure audio output
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.LINEAR16,
                sample_rate_hertz=24000
            )
            
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.synthesize_speech(
                    input=synthesis_input,
                    voice=voice,
                    audio_config=audio_config
                )
            )
            
            logger.info(f"Synthesized speech for text: {text[:50]}...")
            return response.audio_content
            
        except Exception as e:
            logger.error(f"Error synthesizing speech: {e}")
            return None

# Global service instances
stt_service = SpeechToTextService()
tts_service = TextToSpeechService()