"""
WebSocket message handling for Gemini Text-based Proxy Server
"""

import logging
import json
import asyncio
import base64
import traceback
import time
from typing import Optional
from websockets.legacy.server import WebSocketServerProtocol

from core.session import create_session, remove_session, SessionState
from core.speech_services import stt_service, tts_service

from .client_manager import client_manager

from config.config import ApiConfig, ClientType

# Import Model Armor only if enabled
if ApiConfig.MODEL_ARMOR_ENABLED:
    from core.model_armor import model_armor_client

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

async def process_text_message(websocket: WebSocketServerProtocol, text: str, session: SessionState, enable_audio: bool = False, model_armor_enabled: bool = None, streaming_enabled: bool = None) -> None:
    """Process a text message through the pipeline"""
    
    # Use client-provided settings or fall back to server config
    use_model_armor = model_armor_enabled if model_armor_enabled is not None else ApiConfig.MODEL_ARMOR_ENABLED
    use_streaming = streaming_enabled if streaming_enabled is not None else ApiConfig.STREAMING_ENABLED
    
    # Start total timing
    total_start_time = time.time()
    timings = {}
    
    try:
        # Step 1: Model Armor sanitization (optional)
        if use_model_armor:
            armor_start_time = time.time()
            sanitization_result = await model_armor_client.sanitize_user_prompt(text)
            timings['model_armor_input'] = round((time.time() - armor_start_time) * 1000, 2)
            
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
                
                total_time = round((time.time() - total_start_time) * 1000, 2)
                logger.info(f"⏱️ Request completed (BLOCKED) - Total: {total_time}ms | Model Armor Input: {timings['model_armor_input']}ms")
                return
            
            logger.info(f"User prompt passed Model Armor check (risk: {sanitization_result['risk_level']}) - {timings['model_armor_input']}ms")
        else:
            logger.debug("Model Armor disabled, skipping user prompt sanitization")
            timings['model_armor_input'] = 0
        
        
        if use_streaming:
            logger.info(f"Using streaming mode (Model Armor: {use_model_armor}, Streaming: {use_streaming})")
            await process_streaming_response(websocket, text, session, timings, total_start_time, enable_audio)
        else:
            logger.info(f"Using non-streaming mode (Model Armor: {use_model_armor}, Streaming: {use_streaming})")
            await process_non_streaming_response(websocket, text, session, timings, total_start_time, enable_audio, use_model_armor)
        
    except Exception as e:
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.error(f"⏱️ Request failed with error - Total: {total_time}ms | Error: {e}")
        logger.error(f"Full traceback:\n{traceback.format_exc()}")
        await send_error_message(websocket, {
            "message": "Error processing message",
            "error_type": "processing_error"
        })

async def process_streaming_response(websocket: WebSocketServerProtocol, text: str, session: SessionState, timings: dict, total_start_time: float, enable_audio: bool = False) -> None:
    """Process response with streaming (when Model Armor is disabled)"""
    try:
        # Send to AI client with streaming
        logger.info("Sending text to AI with streaming...")
        ai_start_time = time.time()
        
        if enable_audio:
            # Use streaming TTS when audio is enabled
            logger.info("Using streaming TTS for real-time audio generation...")
            await process_streaming_response_with_audio(websocket, text, session, timings, total_start_time, ai_start_time)
        else:
            # Text-only streaming (original behavior)
            full_response = ""
            async for chunk in session.send_message_stream(text):
                if chunk:
                    full_response += chunk
                    # Send each chunk immediately to client
                    await websocket.send(json.dumps({
                        "type": "text_chunk",
                        "data": chunk
                    }))
            
            timings['ai_inference'] = round((time.time() - ai_start_time) * 1000, 2)
            
            if not full_response:
                await websocket.send(json.dumps({
                    "type": "error",
                    "data": {"message": "No response from AI"}
                }))
                
                total_time = round((time.time() - total_start_time) * 1000, 2)
                logger.error(f"⏱️ Streaming request failed (NO AI RESPONSE) - Total: {total_time}ms | Timings: {timings}")
                return
            
            logger.info(f"AI streaming response completed - {timings['ai_inference']}ms")
            
            # Send complete text response for compatibility
            await websocket.send(json.dumps({
                "type": "text",
                "data": full_response
            }))
            
            timings['tts'] = 0
            timings['send_audio'] = 0
        
        # Send turn complete
        await websocket.send(json.dumps({
            "type": "turn_complete"
        }))
        
        # Log final timing summary
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.info(f"⏱️ Streaming request completed successfully - Total: {total_time}ms | "
                   f"Model Armor In: {timings['model_armor_input']}ms | "
                   f"AI Inference: {timings['ai_inference']}ms | "
                   f"TTS: {timings['tts']}ms | "
                   f"Send Audio: {timings['send_audio']}ms")
        
    except Exception as e:
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.error(f"⏱️ Streaming request failed with error - Total: {total_time}ms | Error: {e}")
        raise

async def process_streaming_response_with_audio(websocket: WebSocketServerProtocol, text: str, session: SessionState, timings: dict, total_start_time: float, ai_start_time: float) -> None:
    """Process streaming response with streaming TTS for real-time audio generation"""
    try:
        # Create async generator for text chunks
        async def text_chunk_generator():
            full_response = ""
            async for chunk in session.send_message_stream(text):
                if chunk:
                    full_response += chunk
                    # Send text chunk to client immediately
                    await websocket.send(json.dumps({
                        "type": "text_chunk",
                        "data": chunk
                    }))
                    # Yield chunk for TTS processing
                    yield chunk
            
            # Store timing when AI inference is complete
            timings['ai_inference'] = round((time.time() - ai_start_time) * 1000, 2)
            
            if not full_response:
                await websocket.send(json.dumps({
                    "type": "error",
                    "data": {"message": "No response from AI"}
                }))
                return
            
            logger.info(f"AI streaming response completed - {timings['ai_inference']}ms")
            
            # Send complete text response for compatibility
            await websocket.send(json.dumps({
                "type": "text",
                "data": full_response
            }))
        
        # Start streaming TTS
        logger.info("Starting streaming TTS...")
        tts_start_time = time.time()
        total_audio_bytes = 0
        audio_chunks_sent = 0
        
        async for audio_chunk in tts_service.streaming_synthesize_speech(text_chunk_generator()):
            if audio_chunk:
                # Convert audio chunk to base64 and send immediately
                audio_base64 = base64.b64encode(audio_chunk).decode('utf-8')
                await websocket.send(json.dumps({
                    "type": "audio_chunk",
                    "data": audio_base64
                }))
                
                total_audio_bytes += len(audio_chunk)
                audio_chunks_sent += 1
                logger.debug(f"Sent audio chunk {audio_chunks_sent}: {len(audio_chunk)} bytes")
        
        timings['tts'] = round((time.time() - tts_start_time) * 1000, 2)
        timings['send_audio'] = timings['tts']  # For streaming, these are combined
        
        logger.info(f"Streaming TTS completed - {timings['tts']}ms, "
                   f"{audio_chunks_sent} chunks, {total_audio_bytes} total bytes")
        
        # Send audio complete signal
        await websocket.send(json.dumps({
            "type": "audio_complete"
        }))
        
    except Exception as e:
        logger.error(f"Error in streaming response with audio: {e}")
        # Set default timings on error
        if 'ai_inference' not in timings:
            timings['ai_inference'] = round((time.time() - ai_start_time) * 1000, 2)
        timings['tts'] = 0
        timings['send_audio'] = 0
        raise

async def process_non_streaming_response(websocket: WebSocketServerProtocol, text: str, session: SessionState, timings: dict, total_start_time: float, enable_audio: bool = False, use_model_armor: bool = None) -> None:
    """Process response without streaming (when Model Armor is enabled or streaming is disabled)"""
    try:
        # Step 2: Send to AI client
        logger.info("Sending text to AI...")
        ai_start_time = time.time()
        response_text = session.send_message(text)
        timings['ai_inference'] = round((time.time() - ai_start_time) * 1000, 2)
        
        if not response_text:
            await websocket.send(json.dumps({
                "type": "error",
                "data": {"message": "No response from AI"}
            }))
            
            total_time = round((time.time() - total_start_time) * 1000, 2)
            logger.error(f"⏱️ Request failed (NO AI RESPONSE) - Total: {total_time}ms | Timings: {timings}")
            return
        
        logger.info(f"AI response received - {timings['ai_inference']}ms")
        
        # Step 3: Sanitize Model response (optional)
        if use_model_armor:
            armor_output_start_time = time.time()
            response_sanitization = await model_armor_client.sanitize_model_response(response_text)
            timings['model_armor_output'] = round((time.time() - armor_output_start_time) * 1000, 2)
            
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
                
                total_time = round((time.time() - total_start_time) * 1000, 2)
                logger.info(f"⏱️ Request completed (OUTPUT BLOCKED) - Total: {total_time}ms | Model Armor Output: {timings['model_armor_output']}ms | Timings: {timings}")
                return
            
            logger.info(f"Model response passed Model Armor check (risk: {response_sanitization['risk_level']}) - {timings['model_armor_output']}ms")
        else:
            logger.debug("Model Armor disabled, skipping model response sanitization")
            timings['model_armor_output'] = 0
        
        
        # Step 4: Send text response
        send_start_time = time.time()
        await websocket.send(json.dumps({
            "type": "text",
            "data": response_text
        }))
        timings['send_response'] = round((time.time() - send_start_time) * 1000, 2)
        
        # Step 5: Generate audio if requested
        if enable_audio:
            logger.info("Generating audio for response...")
            tts_start_time = time.time()
            audio_data = await tts_service.synthesize_speech(response_text)
            timings['tts'] = round((time.time() - tts_start_time) * 1000, 2)
            
            if audio_data:
                # Convert audio to base64
                audio_send_start_time = time.time()
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')
                await websocket.send(json.dumps({
                    "type": "audio",
                    "data": audio_base64
                }))
                timings['send_audio'] = round((time.time() - audio_send_start_time) * 1000, 2)
                logger.info(f"Audio response sent - TTS: {timings['tts']}ms, Send: {timings['send_audio']}ms")
            else:
                logger.warning("Failed to generate audio")
                timings['tts'] = timings.get('tts', 0)
                timings['send_audio'] = 0
        else:
            timings['tts'] = 0
            timings['send_audio'] = 0
        
        # Send turn complete
        await websocket.send(json.dumps({
            "type": "turn_complete"
        }))
        
        # Log final timing summary
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.info(f"⏱️ Request completed successfully - Total: {total_time}ms | "
                   f"Model Armor In: {timings['model_armor_input']}ms | "
                   f"AI Inference: {timings['ai_inference']}ms | "
                   f"Model Armor Out: {timings['model_armor_output']}ms | "
                   f"Send Response: {timings['send_response']}ms | "
                   f"TTS: {timings['tts']}ms | "
                   f"Send Audio: {timings['send_audio']}ms")
        
    except Exception as e:
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.error(f"⏱️ Request failed with error - Total: {total_time}ms | Error: {e}")
        raise

async def process_audio_message(websocket: WebSocketServerProtocol, audio_data: str, session: SessionState, enable_audio: bool = False, model_armor_enabled: bool = None, streaming_enabled: bool = None) -> None:
    """Process an audio message through STT -> Model Armor -> Gemini -> TTS pipeline"""
    
    # Start total timing for audio pipeline
    total_start_time = time.time()
    timings = {}
    
    try:
        # Step 1: Convert base64 audio to bytes
        decode_start_time = time.time()
        try:
            audio_bytes = base64.b64decode(audio_data)
            timings['audio_decode'] = round((time.time() - decode_start_time) * 1000, 2)
        except Exception as e:
            logger.error(f"Failed to decode audio data: {e}")
            await send_error_message(websocket, {
                "message": "Invalid audio data",
                "error_type": "audio_decode_error"
            })
            
            total_time = round((time.time() - total_start_time) * 1000, 2)
            logger.error(f"⏱️ Audio request failed (DECODE ERROR) - Total: {total_time}ms")
            return
        
        # Step 2: Speech-to-Text
        logger.info("Transcribing audio...")
        stt_start_time = time.time()
        transcription = await stt_service.transcribe_audio(audio_bytes)
        timings['stt'] = round((time.time() - stt_start_time) * 1000, 2)
        
        if not transcription:
            await websocket.send(json.dumps({
                "type": "error",
                "data": {"message": "Could not transcribe audio"}
            }))
            
            total_time = round((time.time() - total_start_time) * 1000, 2)
            logger.error(f"⏱️ Audio request failed (STT FAILED) - Total: {total_time}ms | "
                        f"Audio Decode: {timings['audio_decode']}ms | STT: {timings['stt']}ms")
            return
        
        logger.info(f"Audio transcribed: {transcription} - STT: {timings['stt']}ms")
        
        # Step 3: Send transcription to client for display
        send_transcription_start = time.time()
        await websocket.send(json.dumps({
            "type": "input_transcription",
            "data": transcription
        }))
        timings['send_transcription'] = round((time.time() - send_transcription_start) * 1000, 2)
        
        # Log audio preprocessing timing
        logger.info(f"⏱️ Audio preprocessing completed - "
                   f"Decode: {timings['audio_decode']}ms | "
                   f"STT: {timings['stt']}ms | "
                   f"Send Transcription: {timings['send_transcription']}ms")
        
        # Step 4: Process transcription as text message (this will have its own timing)
        text_processing_start = time.time()
        await process_text_message(websocket, transcription, session, enable_audio=enable_audio, model_armor_enabled=model_armor_enabled, streaming_enabled=streaming_enabled)
        text_processing_time = round((time.time() - text_processing_start) * 1000, 2)
        
        # Log complete audio pipeline timing
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.info(f"⏱️ Complete audio pipeline finished - Total: {total_time}ms | "
                   f"Audio Processing: {timings['audio_decode'] + timings['stt'] + timings['send_transcription']}ms | "
                   f"Text Processing: {text_processing_time}ms")
        
    except Exception as e:
        total_time = round((time.time() - total_start_time) * 1000, 2)
        logger.error(f"⏱️ Audio request failed with error - Total: {total_time}ms | Error: {e}")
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
                    model_armor_enabled = data.get("model_armor_enabled", None)
                    streaming_enabled = data.get("streaming_enabled", None)
                    
                    if text_input.strip():
                        # Process in background task
                        session.current_task = asyncio.create_task(
                            process_text_message(websocket, text_input, session, enable_audio, model_armor_enabled, streaming_enabled)
                        )
                        await session.current_task
                    
                elif msg_type == "audio":
                    audio_data = data.get("data", "")
                    enable_audio = data.get("enable_audio", True)  # Default to audio response for audio input
                    model_armor_enabled = data.get("model_armor_enabled", None)
                    streaming_enabled = data.get("streaming_enabled", None)
                    
                    if audio_data:
                        # Process in background task
                        session.current_task = asyncio.create_task(
                            process_audio_message(websocket, audio_data, session, enable_audio, model_armor_enabled, streaming_enabled)
                        )
                        await session.current_task
                
                elif msg_type == "reset":
                    # Reset conversation
                    session.reset_conversation()
                    await websocket.send(json.dumps({
                        "type": "conversation_reset"
                    }))
                    logger.info("Conversation reset")
                
                elif msg_type == "switch_model":
                    # Switch AI model
                    model_type = data.get("model_type", "").lower()
                    if model_type in ["openai", "gemini"]:
                        try:
                            new_client_type = ClientType.OPENAI if model_type == "openai" else ClientType.GEMINI
                            
                            # Get/create the new client
                            new_client = client_manager.get_client(new_client_type)
                            if new_client and new_client.is_ready():
                                # Update session to use new client type
                                session.client_type = new_client_type
                                session.reset_conversation()  # Reset conversation with new model
                                
                                await websocket.send(json.dumps({
                                    "type": "model_switched",
                                    "data": {
                                        "model_type": model_type,
                                        "success": True,
                                        "message": f"Switched to {model_type.title()} model"
                                    }
                                }))
                                logger.info(f"Session {session.session_id} switched to {model_type} model")
                            else:
                                await websocket.send(json.dumps({
                                    "type": "model_switched", 
                                    "data": {
                                        "model_type": model_type,
                                        "success": False,
                                        "message": f"Failed to initialize {model_type.title()} client"
                                    }
                                }))
                                logger.warning(f"Failed to switch to {model_type} for session {session.session_id}")
                        except Exception as e:
                            await websocket.send(json.dumps({
                                "type": "model_switched",
                                "data": {
                                    "model_type": model_type,
                                    "success": False,
                                    "message": f"Error switching to {model_type.title()}: {str(e)}"
                                }
                            }))
                            logger.error(f"Error switching model for session {session.session_id}: {e}")
                    else:
                        await websocket.send(json.dumps({
                            "type": "model_switched",
                            "data": {
                                "success": False,
                                "message": "Invalid model type. Use 'openai' or 'gemini'"
                            }
                        }))
                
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
        session = await create_session(session_id, client_type=ApiConfig.CLIENT_TYPE)
        
        # Ensure the global client is initialized
        client = client_manager.get_client(ApiConfig.CLIENT_TYPE)

        if not client or not client.is_ready():
            await send_error_message(websocket, {
                "message": "Failed to initialize AI client",
                "error_type": "initialization_error"
            })
            return
        
        # Send ready message to client with default configuration
        await websocket.send(json.dumps({
            "ready": True,
            "config": {
                "default_model": ApiConfig.CLIENT_TYPE.value,
                "streaming_enabled": ApiConfig.STREAMING_ENABLED,
                "model_armor_enabled": ApiConfig.MODEL_ARMOR_ENABLED
            }
        }))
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