# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
WebSocket message handling for Gemini Multimodal Live Proxy Server
"""

import logging
import json
import asyncio
import base64
import traceback
from typing import Any, Optional
from google.genai import types

from core.tool_handler import execute_tool
from core.session import create_session, remove_session, SessionState
from core.gemini_client import create_gemini_session
from core.model_armor import model_armor_client

logger = logging.getLogger(__name__)

async def send_error_message(websocket: Any, error_data: dict) -> None:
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
            if session.current_tool_execution:
                session.current_tool_execution.cancel()
                try:
                    await session.current_tool_execution
                except asyncio.CancelledError:
                    pass
            
            # Close Gemini session
            if session.genai_session:
                try:
                    await session.genai_session.close()
                except Exception as e:
                    logger.error(f"Error closing Gemini session: {e}")
            
            # Remove session from active sessions
            remove_session(session_id)
            logger.info(f"Session {session_id} cleaned up and ended")
    except Exception as cleanup_error:
        logger.error(f"Error during session cleanup: {cleanup_error}")

async def handle_messages(websocket: Any, session: SessionState) -> None:
    """Handles bidirectional message flow between client and Gemini."""
    client_task = None
    gemini_task = None
    
    try:
        async with asyncio.TaskGroup() as tg:
            # Task 1: Handle incoming messages from client
            client_task = tg.create_task(handle_client_messages(websocket, session))
            # Task 2: Handle responses from Gemini
            gemini_task = tg.create_task(handle_gemini_responses(websocket, session))
    except* Exception as eg:
        handled = False
        for exc in eg.exceptions:
            if "Quota exceeded" in str(exc):
                logger.info("Quota exceeded error occurred")
                try:
                    # Send error message for UI handling
                    await send_error_message(websocket, {
                        "message": "Quota exceeded.",
                        "action": "Please wait a moment and try again in a few minutes.",
                        "error_type": "quota_exceeded"
                    })
                    # Send text message to show in chat
                    await websocket.send(json.dumps({
                        "type": "text",
                        "data": "⚠️ Quota exceeded. Please wait a moment and try again in a few minutes."
                    }))
                    handled = True
                    break
                except Exception as send_err:
                    logger.error(f"Failed to send quota error message: {send_err}")
            elif "connection closed" in str(exc).lower():
                logger.info("WebSocket connection closed")
                handled = True
                break
        
        if not handled:
            # For other errors, log and re-raise
            logger.error(f"Error in message handling: {eg}")
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
            raise
    finally:
        # Cancel tasks if they're still running
        if client_task and not client_task.done():
            client_task.cancel()
            try:
                await client_task
            except asyncio.CancelledError:
                pass
        
        if gemini_task and not gemini_task.done():
            gemini_task.cancel()
            try:
                await gemini_task
            except asyncio.CancelledError:
                pass

async def handle_client_messages(websocket: Any, session: SessionState) -> None:
    """Handle incoming messages from the client."""
    try:
        async for message in websocket:
            try:
                
                
                data = json.loads(message)
                
                if "type" in data:
                    msg_type = data["type"]
                    if msg_type == "audio":
                        logger.debug("Client -> Gemini: Sending audio data...")
                    elif msg_type == "image":
                        logger.debug("Client -> Gemini: Sending image data...")
                    else:
                        # Replace audio data with placeholder in debug output
                        debug_data = data.copy()
                        if "data" in debug_data and debug_data["type"] == "audio":
                            debug_data["data"] = "<audio data>"
                        logger.debug(f"Client -> Gemini: {json.dumps(debug_data, indent=2)}")
                
                # Handle different types of input
                if "type" in data:
                    if data["type"] == "audio":
                        logger.debug("Sending audio to Gemini...")
                        await session.genai_session.send(input={
                            "data": data.get("data"),
                            "mime_type": "audio/pcm"
                        }, end_of_turn=True)
                        logger.debug("Audio sent to Gemini")
                    elif data["type"] == "image":
                        logger.info("Sending image to Gemini...")
                        await session.genai_session.send(input={
                            "data": data.get("data"),
                            "mime_type": "image/jpeg"
                        })
                        logger.info("Image sent to Gemini")
                    elif data["type"] == "text":
                        logger.info("Processing text input from user...")
                        text_input = data.get("data", "")
                        
                        # Sanitize user prompt with Model Armor
                        sanitization_result = await model_armor_client.sanitize_user_prompt(text_input)
                        
                        if sanitization_result['blocked']:
                            logger.warning(f"User prompt blocked by Model Armor: {text_input[:50]}...")
                            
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
                            continue
                        
                        # Use original text (Model Armor doesn't modify content)
                        final_text = text_input
                        
                        # Log sanitization results
                        if sanitization_result['sanitized']:
                            logger.info(f"User prompt passed Model Armor check (risk: {sanitization_result['risk_level']})")
                        else:
                            logger.warning("Model Armor sanitization failed, using original text")
                        
                        logger.info("Sending text to Gemini...")
                        await session.genai_session.send(input=final_text, end_of_turn=True)
                        logger.info("Text sent to Gemini")
                    elif data["type"] == "end":
                        logger.info("Received end signal")
                    else:
                        logger.warning(f"Unsupported message type: {data.get('type')}")
            except Exception as e:
                logger.error(f"Error handling client message: {e}")
                logger.error(f"Full traceback:\n{traceback.format_exc()}")
    except Exception as e:
        if "connection closed" not in str(e).lower():  # Don't log normal connection closes
            logger.error(f"WebSocket connection error: {e}")
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
        raise  # Re-raise to let the parent handle cleanup

async def handle_gemini_responses(websocket: Any, session: SessionState) -> None:
    """Handle responses from Gemini."""
    tool_queue = asyncio.Queue()  # Queue for tool responses
    
    # Start a background task to process tool calls
    tool_processor = asyncio.create_task(process_tool_queue(tool_queue, websocket, session))
    
    try:
        while True:
            async for response in session.genai_session.receive():
                    try:
                        # Replace audio data with placeholder in debug output
                        debug_response = str(response)
                        if 'data=' in debug_response and 'mime_type=\'audio/pcm' in debug_response:
                            debug_response = debug_response.split('data=')[0] + 'data=<audio data>' + debug_response.split('mime_type=')[1]
                        logger.debug(f"Received response from Gemini: {debug_response}")
                        
                        # Log more details about the response structure
                        if hasattr(response, 'server_content') and response.server_content:
                            sc = response.server_content
                            logger.debug(f"server_content attributes: model_turn={hasattr(sc, 'model_turn')}, turn_complete={hasattr(sc, 'turn_complete')}, interrupted={hasattr(sc, 'interrupted')}")
                            if hasattr(sc, 'model_turn') and sc.model_turn:
                                logger.debug(f"model_turn has {len(sc.model_turn.parts)} parts")
                                for i, part in enumerate(sc.model_turn.parts):
                                    part_info = []
                                    if hasattr(part, 'text') and part.text:
                                        part_info.append(f"text='{part.text[:50]}{'...' if len(part.text) > 50 else ''}'")
                                    if hasattr(part, 'inline_data') and part.inline_data:
                                        part_info.append(f"inline_data(mime_type={part.inline_data.mime_type})")
                                    logger.debug(f"  Part {i}: {', '.join(part_info) if part_info else 'no recognized content'}")

                        # If there's a tool call, add it to the queue and continue
                        if response.tool_call:
                            await tool_queue.put(response.tool_call)
                            continue  # Continue processing other responses while tool executes
                        
                        # Process server content (including audio) immediately
                        await process_server_content(websocket, session, response.server_content)
                        
                    except Exception as e:
                        logger.error(f"Error handling Gemini response: {e}")
                        logger.error(f"Full traceback:\n{traceback.format_exc()}")
    finally:
        # Cancel and clean up tool processor
        if tool_processor and not tool_processor.done():
            tool_processor.cancel()
            try:
                await tool_processor
            except asyncio.CancelledError:
                pass
        
        # Clear any remaining items in the queue
        while not tool_queue.empty():
            try:
                tool_queue.get_nowait()
                tool_queue.task_done()
            except asyncio.QueueEmpty:
                break

async def process_tool_queue(queue: asyncio.Queue, websocket: Any, session: SessionState):
    """Process tool calls from the queue."""
    while True:
        tool_call = await queue.get()
        try:
            function_responses = []
            for function_call in tool_call.function_calls:
                # Store the tool execution in session state
                session.current_tool_execution = asyncio.current_task()
                
                # Send function call to client (for UI feedback)
                await websocket.send(json.dumps({
                    "type": "function_call",
                    "data": {
                        "name": function_call.name,
                        "args": function_call.args
                    }
                }))
                
                tool_result = await execute_tool(function_call.name, function_call.args)
                
                # Send function response to client
                await websocket.send(json.dumps({
                    "type": "function_response",
                    "data": tool_result
                }))
                
                function_responses.append(
                    types.FunctionResponse(
                        name=function_call.name,
                        id=function_call.id,
                        response=tool_result
                    )
                )
                
                session.current_tool_execution = None
            
            if function_responses:
                tool_response = types.LiveClientToolResponse(
                    function_responses=function_responses
                )
                await session.genai_session.send(input=tool_response)
        except Exception as e:
            logger.error(f"Error processing tool call: {e}")
        finally:
            queue.task_done()

async def process_server_content(websocket: Any, session: SessionState, server_content: Any):
    """Process server content including audio and text."""
    logger.debug(f"Session blocked ? {session.response_blocked}")
    if hasattr(server_content, 'turn_complete') and server_content.turn_complete:
        logger.debug("Turn complete detected")
        await websocket.send(json.dumps({
            "type": "turn_complete"
        }))
        session.received_model_response = False
        session.is_receiving_response = False
        # Reset the blocked flag for new user input
        session.response_blocked = False
    
    # Check for interruption first
    if hasattr(server_content, 'interrupted') and server_content.interrupted:
        logger.info("Interruption detected from Gemini")
        await websocket.send(json.dumps({
            "type": "interrupted",
            "data": {
                "message": "Response interrupted by user input"
            }
        }))
        session.is_receiving_response = False
        session.response_blocked = False
        return

    # Check if session is already blocked - if so, skip all processing
    if session.response_blocked:
        logger.debug("Skipping content processing - session is blocked")
        return
    
    if hasattr(server_content, 'output_transcription') and server_content.output_transcription and server_content.output_transcription.text:
        logger.debug(f"Processing output transcription: {server_content.output_transcription.text}")
        
        # Sanitize output transcription with Model Armor
        sanitization_result = await model_armor_client.sanitize_model_response(server_content.output_transcription.text)
        
        if not sanitization_result['blocked']:
            # Use original text (Model Armor doesn't modify content)
            final_transcription = server_content.output_transcription.text
            
            # Log sanitization results
            if sanitization_result['sanitized']:
                logger.info(f"Output transcription passed Model Armor check (risk: {sanitization_result['risk_level']})")
            else:
                logger.warning("Model Armor sanitization failed for transcription, using original text")
            
            await websocket.send(json.dumps({
                "type": "output_transcription",
                "data": final_transcription
            }))
        else:
            logger.warning(f"Output transcription blocked by Model Armor: {server_content.output_transcription.text[:50]}...")
            
            # Mark session as blocked to prevent subsequent audio output
            session.response_blocked = True
            
            # Prepare detailed blocking message for transcription
            block_details = model_armor_client.prepare_block_details(
                sanitization_result,
                "Audio transcription was blocked due to safety concerns.",
                "output_transcription",
                transcription_blocked=True
            )
            
            # Raise exception to interrupt entire response processing
            logger.info("Blocking audio output due to unsafe transcription")
            
            # Send blocked content message
            await websocket.send(json.dumps({
                "type": "blocked_content",
                "data": block_details
            }))
            
            logger.info("Session blocked - subsequent audio/text will be skipped")
            return
            
    # Process input transcription (audio input from user)
    if hasattr(server_content, 'input_transcription') and server_content.input_transcription and server_content.input_transcription.text:
        logger.debug(f"Processing input transcription: {server_content.input_transcription.text}")
        
        # Sanitize user input transcription with Model Armor
        sanitization_result = await model_armor_client.sanitize_user_prompt(server_content.input_transcription.text)
        
        if not sanitization_result['blocked']:
            # If not blocked, send the transcription
            await websocket.send(json.dumps({
                "type": "input_transcription",
                "data": server_content.input_transcription.text
            }))
        else:
            # If blocked, log and notify client, and interrupt the session
            logger.warning(f"Input transcription blocked by Model Armor: {server_content.input_transcription.text[:50]}...")
            
            # Mark session as blocked and stop generation
            session.response_blocked = True
            
            # Prepare detailed blocking message
            block_details = model_armor_client.prepare_block_details(
                sanitization_result,
                "Your audio input was blocked due to safety concerns. Please modify your request.",
                "input_transcription",
                user_input_blocked=True
            )
            
            # Raise exception to interrupt entire response processing
            logger.info("Interrupting generation due to blocked input transcription")
            
            # Send blocked content message
            await websocket.send(json.dumps({
                "type": "blocked_content",
                "data": block_details
            }))
            
            logger.info("Session blocked - subsequent audio/text will be skipped")
            return

    if server_content.model_turn:
        logger.debug(f"Processing model_turn with {len(server_content.model_turn.parts)} parts")
        session.received_model_response = True
        session.is_receiving_response = True
        for i, part in enumerate(server_content.model_turn.parts):
            logger.debug(f"Part {i}: has inline_data={hasattr(part, 'inline_data') and part.inline_data is not None}, has text={hasattr(part, 'text') and part.text is not None}")
            if hasattr(part, 'inline_data') and part.inline_data:
                logger.debug(f"SENDING AUDIO: mime_type={part.inline_data.mime_type}, data_size={len(part.inline_data.data) if part.inline_data.data else 0}")
                audio_base64 = base64.b64encode(part.inline_data.data).decode('utf-8')
                await websocket.send(json.dumps({
                    "type": "audio",
                    "data": audio_base64
                }))
            elif hasattr(part, 'text') and part.text:
                logger.debug(f"Processing text response from Gemini: {part.text}")
                
                # Sanitize model response with Model Armor
                sanitization_result = await model_armor_client.sanitize_model_response(part.text)
                
                if sanitization_result['blocked']:
                    logger.warning(f"Model response blocked by Model Armor: {part.text[:50]}...")
                    
                    # Mark session as blocked to prevent audio output
                    session.response_blocked = True
                    
                    # Prepare detailed blocking message
                    block_details = model_armor_client.prepare_block_details(
                        sanitization_result,
                        "The model's response was blocked due to safety concerns.",
                        "model_response",
                        model_response_blocked=True
                    )
                    
                    # Raise exception to interrupt entire response processing
                    logger.info("Blocking model text response due to safety concerns")
                    
                    # Send blocked content message
                    await websocket.send(json.dumps({
                        "type": "blocked_content",
                        "data": block_details
                    }))
                    
                    logger.info("Session blocked - subsequent audio/text will be skipped")
                    
                    continue
                
                # Use original text (Model Armor doesn't modify content)
                final_text = part.text
                
                # Log sanitization results
                if sanitization_result['sanitized']:
                    logger.info(f"Model response passed Model Armor check (risk: {sanitization_result['risk_level']})")
                else:
                    logger.warning("Model Armor sanitization failed, using original text")
                
                logger.debug(f"SENDING TEXT: {final_text}")
                await websocket.send(json.dumps({
                    "type": "text",
                    "data": final_text
                }))
            else:
                logger.warning(f"Part {i} has no recognized content: {part}")
    else:
        logger.debug("No model_turn in server_content")

async def handle_client(websocket: Any) -> None:
    """Handles a new client connection."""
    session_id = str(id(websocket))
    session = create_session(session_id)
    
    try:
        # Create and initialize Gemini session
        async with await create_gemini_session() as gemini_session:
            session.genai_session = gemini_session
            
            # Send ready message to client
            await websocket.send(json.dumps({"ready": True}))
            logger.info(f"New session started: {session_id}")
            
            try:
                # Start message handling
                await handle_messages(websocket, session)
            except Exception as e:
                if "code = 1006" in str(e) or "connection closed abnormally" in str(e).lower():
                    logger.info(f"Browser disconnected or refreshed for session {session_id}")
                    await send_error_message(websocket, {
                        "message": "Connection closed unexpectedly",
                        "action": "Reconnecting...",
                        "error_type": "connection_closed"
                    })
                else:
                    raise
            
    except asyncio.TimeoutError:
        logger.info(f"Session {session_id} timed out - this is normal for long idle periods")
        await send_error_message(websocket, {
            "message": "Session timed out due to inactivity.",
            "action": "You can start a new conversation.",
            "error_type": "timeout"
        })
    except Exception as e:
        logger.error(f"Error in handle_client: {e}")
        logger.error(f"Full traceback:\n{traceback.format_exc()}")
        
        if "connection closed" in str(e).lower() or "websocket" in str(e).lower():
            logger.info(f"WebSocket connection closed for session {session_id}")
            # No need to send error message as connection is already closed
        else:
            await send_error_message(websocket, {
                "message": "An unexpected error occurred.",
                "action": "Please try again.",
                "error_type": "general"
            })
    finally:
        # Always ensure cleanup happens
        await cleanup_session(session, session_id) 