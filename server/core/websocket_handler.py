"""
WebSocket message handling for Gemini Text-based Proxy Server
"""

import logging
import json
import asyncio
import base64
import traceback
from typing import Optional
from websockets.legacy.server import WebSocketServerProtocol

from core.session import create_session, remove_session, SessionState
from core.model_armor import model_armor_client
from core.speech_services import stt_service, tts_service

from .client_manager import client_manager

from config.config import api_config

logger = logging.getLogger(__name__)

async def send_error_message(websocket: WebSocketServerProtocol, error_data: dict) -> None:
    """Send formatted error message to client."""
    try:
        await websocket.send(json.dumps({
            "type": "error",
            "data": error_data
        }))
    except Exception as e:
        logger.error(f"Failed to send error message: {e}")

async def cleanup_session(session: Optional[SessionState], session_id: str) -> None:
    """Clean up session resources."""
    try:
        if session:
            # Cancel any running tasks
            if hasattr(session, 'current_task') and session.current_task:
                session.current_task.cancel()
                try:
                    await session.current_task
                except asyncio.CancelledError:
                    pass
            
            # Remove session from active sessions
            remove_session(session_id)
            logger.info(f"Session {session_id} cleaned up and ended")
    except Exception as cleanup_error:
        logger.error(f"Error during session cleanup: {cleanup_error}")

async def process_text_message(websocket: WebSocketServerProtocol, text: str, session: SessionState, enable_audio: bool = False) -> None:
    """Process a text message through the pipeline"""
    try:
        # Step 1: Model Armor sanitization
        sanitization_result = await model_armor_client.sanitize_user_prompt(text)
        
        if sanitization_result['blocked']:
            logger.warning(f"User prompt blocked by Model Armor: {text[:50]}...")
            
            # Prepare detailed blocking message
            block_details = model_armor_client.prepare_block_details(
                sanitization_result,
                "Your message was blocked due to safety concerns.",
                "user_prompt",
                original_blocked=True
            )
            
            # Send blocked message to client
            await websocket.send(json.dumps({
                "type": "blocked_content",
                "data": block_details
            }))
            return
        
        logger.info(f"User prompt passed Model Armor check (risk: {sanitization_result['risk_level']})")
        
        # Step 2: Send to AI client
        logger.info("Sending text to AI...")
        response_text = session.send_message(text)
        
        if not response_text:
            await websocket.send(json.dumps({
                "type": "error",
                "data": {"message": "No response from AI"}
            }))
            return
        
        # Step 3: Sanitize Model response
        response_sanitization = await model_armor_client.sanitize_model_response(response_text)
        
        if response_sanitization['blocked']:
            logger.warning(f"Model response blocked by Model Armor: {response_text[:50]}...")
            
            # Prepare detailed blocking message
            block_details = model_armor_client.prepare_block_details(
                response_sanitization,
                "The AI's response was blocked due to safety concerns.",
                "model_response",
                model_response_blocked=True
            )
            
            # Send blocked content message
            await websocket.send(json.dumps({
                "type": "blocked_content",
                "data": block_details
            }))
            return
        
        logger.info(f"Model response passed Model Armor check (risk: {response_sanitization['risk_level']})")
        
        # Note: conversation history is already handled in session.send_message()
        
        # Step 4: Send text response
        await websocket.send(json.dumps({
            "type": "text",
            "data": response_text
        }))
        
        # Step 5: Generate audio if requested
        if enable_audio:
            logger.info("Generating audio for response...")
            audio_data = await tts_service.synthesize_speech(response_text)
            
            if audio_data:
                # Convert audio to base64
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')
                await websocket.send(json.dumps({
                    "type": "audio",
                    "data": audio_base64
                }))
                logger.info("Audio response sent")
            else:
                logger.warning("Failed to generate audio")
        
        # Send turn complete
        await websocket.send(json.dumps({
            "type": "turn_complete"
        }))
        
    except Exception as e:
        logger.error(f"Error processing text message: {e}")
        logger.error(f"Full traceback:\n{traceback.format_exc()}")
        await send_error_message(websocket, {
            "message": "Error processing message",
            "error_type": "processing_error"
        })

async def process_audio_message(websocket: WebSocketServerProtocol, audio_data: str, session: SessionState, enable_audio: bool = False) -> None:
    """Process an audio message through STT -> Model Armor -> Gemini -> TTS pipeline"""
    try:
        # Step 1: Convert base64 audio to bytes
        try:
            audio_bytes = base64.b64decode(audio_data)
        except Exception as e:
            logger.error(f"Failed to decode audio data: {e}")
            await send_error_message(websocket, {
                "message": "Invalid audio data",
                "error_type": "audio_decode_error"
            })
            return
        
        # Step 2: Speech-to-Text
        logger.info("Transcribing audio...")
        transcription = await stt_service.transcribe_audio(audio_bytes)
        
        if not transcription:
            await websocket.send(json.dumps({
                "type": "error",
                "data": {"message": "Could not transcribe audio"}
            }))
            return
        
        logger.info(f"Audio transcribed: {transcription}")
        
        # Step 3: Send transcription to client for display
        await websocket.send(json.dumps({
            "type": "input_transcription",
            "data": transcription
        }))
        
        # Step 4: Process transcription as text message
        await process_text_message(websocket, transcription, session, enable_audio=enable_audio)
        
    except Exception as e:
        logger.error(f"Error processing audio message: {e}")
        logger.error(f"Full traceback:\n{traceback.format_exc()}")
        await send_error_message(websocket, {
            "message": "Error processing audio",
            "error_type": "audio_processing_error"
        })

async def handle_client_messages(websocket: WebSocketServerProtocol, session: SessionState) -> None:
    """Handle incoming messages from the client."""
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                
                if "type" not in data:
                    logger.warning("Received message without type")
                    continue
                
                msg_type = data["type"]
                logger.debug(f"Received message type: {msg_type}")
                
                # Handle different types of input
                if msg_type == "text":
                    text_input = data.get("data", "")
                    enable_audio = data.get("enable_audio", False)
                    
                    if text_input.strip():
                        # Process in background task
                        session.current_task = asyncio.create_task(
                            process_text_message(websocket, text_input, session, enable_audio)
                        )
                        await session.current_task
                    
                elif msg_type == "audio":
                    audio_data = data.get("data", "")
                    enable_audio = data.get("enable_audio", True)  # Default to audio response for audio input
                    
                    if audio_data:
                        # Process in background task
                        session.current_task = asyncio.create_task(
                            process_audio_message(websocket, audio_data, session, enable_audio)
                        )
                        await session.current_task
                
                elif msg_type == "reset":
                    # Reset conversation
                    session.reset_conversation()
                    await websocket.send(json.dumps({
                        "type": "conversation_reset"
                    }))
                    logger.info("Conversation reset")
                
                else:
                    logger.warning(f"Unsupported message type: {msg_type}")
                    
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON message: {e}")
                await send_error_message(websocket, {
                    "message": "Invalid message format",
                    "error_type": "json_error"
                })
            except Exception as e:
                logger.error(f"Error handling client message: {e}")
                logger.error(f"Full traceback:\n{traceback.format_exc()}")
                await send_error_message(websocket, {
                    "message": "Error processing message",
                    "error_type": "message_error"
                })
                
    except Exception as e:
        if "connection closed" not in str(e).lower():
            logger.error(f"WebSocket connection error: {e}")
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
        raise

async def handle_client(websocket: WebSocketServerProtocol) -> None:
    """Handles a new client connection."""
    session_id = str(id(websocket))
    
    try:
        # Create session
        session = await create_session(session_id, client_type=api_config.client_type)
        
        # Ensure the global client is initialized
        client = client_manager.get_client(api_config.client_type)

        if not client or not client.is_ready():
            await send_error_message(websocket, {
                "message": "Failed to initialize AI client",
                "error_type": "initialization_error"
            })
            return
        
        # Send ready message to client
        await websocket.send(json.dumps({"ready": True}))
        logger.info(f"New session started: {session_id}")
        
        try:
            # Start message handling
            await handle_client_messages(websocket, session)
        except Exception as e:
            if "code = 1006" in str(e) or "connection closed abnormally" in str(e).lower():
                logger.info(f"Browser disconnected or refreshed for session {session_id}")
            else:
                raise
        
    except asyncio.TimeoutError:
        logger.info(f"Session {session_id} timed out")
        await send_error_message(websocket, {
            "message": "Session timed out due to inactivity.",
            "action": "You can start a new conversation.",
            "error_type": "timeout"
        })
    except Exception as e:
        logger.error(f"Error in handle_client: {e}")
        logger.error(f"Full traceback:\n{traceback.format_exc()}")
        
        if "connection closed" not in str(e).lower() and "websocket" not in str(e).lower():
            await send_error_message(websocket, {
                "message": "An unexpected error occurred.",
                "action": "Please try again.",
                "error_type": "general"
            })
    finally:
        # Always ensure cleanup happens
        await cleanup_session(session, session_id)