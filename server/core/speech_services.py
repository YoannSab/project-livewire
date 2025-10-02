"""
Google Cloud Speech-to-Text and Text-to-Speech services
"""

import logging
import asyncio
from typing import Optional, AsyncGenerator
from google.cloud import speech_v1 as speech
from google.cloud import texttospeech
from .utils import cleanup_text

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

    async def streaming_synthesize_speech(self, text_stream: AsyncGenerator[str, None], 
                                        voice_name: str = "fr-FR-Neural2-A",
                                        language_code: str = "fr-FR") -> AsyncGenerator[bytes, None]:
        """Convert streaming text to streaming speech audio by accumulating meaningful chunks"""
        try:
            # Configure voice and audio output (reused for all chunks)
            voice = texttospeech.VoiceSelectionParams(
                language_code=language_code,
                name=voice_name,
                ssml_gender=texttospeech.SsmlVoiceGender.FEMALE
            )
            
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.LINEAR16,
                sample_rate_hertz=24000
            )
            
            accumulated_text = ""
            sentence_endings = {'.', '!', '?', ':', ';', '\n'}
            min_chunk_length = 20  # Minimum characters before considering TTS
            
            async for text_chunk in text_stream:
                if text_chunk:
                    text_chunk = cleanup_text(text_chunk)
                    accumulated_text += text_chunk
                    
                    # Check if we have a complete sentence or enough text
                    should_synthesize = False
                    
                    # Check for sentence endings
                    if any(char in text_chunk for char in sentence_endings):
                        should_synthesize = True
                    # Or if we have accumulated enough text
                    elif len(accumulated_text.strip()) >= min_chunk_length:
                        # Find a good breaking point (space, comma, etc.)
                        text_to_check = accumulated_text.strip()
                        if len(text_to_check) >= min_chunk_length:
                            # Look for a natural break point in the last part
                            break_chars = {' ', ',', ';', ':', '-'}
                            last_part = text_to_check[-10:]  # Check last 10 chars
                            if any(char in last_part for char in break_chars):
                                should_synthesize = True
                    
                    if should_synthesize and accumulated_text.strip():
                        try:
                            # Clean up the text for TTS
                            text_to_synthesize = accumulated_text.strip()
                            
                            # Configure synthesis input
                            synthesis_input = texttospeech.SynthesisInput(text=text_to_synthesize)
                            
                            # Run synthesis in thread pool to avoid blocking
                            loop = asyncio.get_event_loop()
                            response = await loop.run_in_executor(
                                None,
                                lambda: self.client.synthesize_speech(
                                    input=synthesis_input,
                                    voice=voice,
                                    audio_config=audio_config
                                )
                            )
                            
                            if response.audio_content:
                                logger.debug(f"Synthesized audio for text: '{text_to_synthesize[:50]}...' ({len(response.audio_content)} bytes)")
                                yield response.audio_content
                                
                            # Reset for next chunk
                            accumulated_text = ""
                            
                        except Exception as chunk_error:
                            logger.error(f"Error synthesizing text '{accumulated_text[:30]}...': {chunk_error}")
                            # Reset and continue
                            accumulated_text = ""
                            continue
            
            # Handle any remaining text at the end
            if accumulated_text.strip():
                try:
                    text_to_synthesize = accumulated_text.strip()
                    synthesis_input = texttospeech.SynthesisInput(text=text_to_synthesize)
                    
                    loop = asyncio.get_event_loop()
                    response = await loop.run_in_executor(
                        None,
                        lambda: self.client.synthesize_speech(
                            input=synthesis_input,
                            voice=voice,
                            audio_config=audio_config
                        )
                    )
                    
                    if response.audio_content:
                        logger.debug(f"Synthesized final audio: '{text_to_synthesize[:50]}...' ({len(response.audio_content)} bytes)")
                        yield response.audio_content
                        
                except Exception as final_error:
                    logger.error(f"Error synthesizing final text: {final_error}")
                    
        except Exception as e:
            logger.error(f"Error in streaming speech synthesis: {e}")
            # Return empty generator on error
            return
            yield  # This line will never execute but makes this a generator


# Global service instances
stt_service = SpeechToTextService()
tts_service = TextToSpeechService()