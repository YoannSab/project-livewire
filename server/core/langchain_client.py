"""
LangChain-based client implementation for model-agnostic architecture
"""

import os
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncGenerator
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage, ToolMessage
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from config.config import ApiConfig, ToolConfig
from .tools import AVAILABLE_TOOLS

logger = logging.getLogger(__name__)

class LangChainClient(ABC):
    """Abstract base class for LangChain-based AI clients"""
    
    def __init__(self, **kwargs):
        """Initialize the client with optional parameters"""
        self.config = kwargs
        self.model_name = None
        self.chat_model: Optional[BaseChatModel] = None
        self.chat_model_with_tools: Optional[BaseChatModel] = None
        self.tools: List[BaseTool] = []
        self.is_initialized = False
        self.chat_sessions: Dict[str, List[BaseMessage]] = {}
        self.system_instructions = self._load_system_instructions()

    @abstractmethod
    def _create_chat_model(self) -> BaseChatModel:
        """Create and return the specific chat model implementation"""
        pass
    
    @abstractmethod
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        pass

    def initialize(self) -> None:
        """Initialize the client"""
        try:
            self.chat_model = self._create_chat_model()
            
            # Setup tools if enabled
            if ToolConfig.TOOL_ENABLED:
                self._setup_tools()
            
            self.is_initialized = True
            logger.info(f"LangChain client initialized successfully with model: {self.model_name}")
            if self.tools:
                tool_names = [tool.name for tool in self.tools]
                logger.info(f"Tools enabled: {tool_names}")
        except Exception as e:
            logger.error(f"Error initializing LangChain client: {str(e)}")
            raise

    def _load_system_instructions(self) -> str:
        """Load system instructions from file"""
        try:
            if ApiConfig.INSTRUCTIONS_FILE and os.path.isfile(ApiConfig.INSTRUCTIONS_FILE):
                with open(ApiConfig.INSTRUCTIONS_FILE, 'r', encoding='utf-8') as f:
                    instructions = f.read().strip()
                    logger.info(f"Loaded system instructions from {ApiConfig.INSTRUCTIONS_FILE}")
                    return instructions
            else:
                logger.warning("Instructions file not found or not specified, using default instructions")
                return "You are a helpful AI assistant."
        except Exception as e:
            logger.warning(f"Failed to load system instructions: {e}")
            return "You are a helpful AI assistant."
    
    def _setup_tools(self) -> None:
        """Setup tools for the chat model"""
        try:
            if ToolConfig.TOOL_ENABLED:
                self.tools = list(AVAILABLE_TOOLS.values())
                if not self.tools:
                    logger.warning("No valid tools found based on configuration")
                    return
                
                if not self.chat_model:
                    raise RuntimeError("Chat model must be initialized before setting up tools")
                self.chat_model_with_tools = self.chat_model.bind_tools(self.tools)
                
                logger.info(f"Tools set up successfully: {[tool.name for tool in self.tools]}")
            else:
                logger.info("Tool usage is disabled in configuration")
        except Exception as e:
            logger.error(f"Error setting up tools: {e}")
            self.tools = []
            self.chat_model_with_tools = None
    
    def create_chat_session(self, session_id: str) -> List[BaseMessage]:
        """Create a new chat session for a given session ID"""
        if not self.is_ready():
            raise RuntimeError("LangChain client not initialized")
        
        # Initialize with system message
        messages = [SystemMessage(content=self.system_instructions)]
        self.chat_sessions[session_id] = messages
        logger.info(f"Created new chat session for session_id: {session_id}")
        return messages
    
    def get_chat_session(self, session_id: str) -> List[BaseMessage]:
        """Get existing chat session or create new one"""
        if session_id not in self.chat_sessions:
            return self.create_chat_session(session_id)
        return self.chat_sessions[session_id]
    
    def send_message(self, message: str, session_id: str = None) -> str:
        """Send a message and get response, with tool calling support"""
        try:
            if not self.is_ready():
                raise RuntimeError("LangChain client not initialized")
            
            if session_id is None:
                session_id = "default"
            
            messages = self.get_chat_session(session_id)
            
            # Add user message
            messages.append(HumanMessage(content=message))
            
            logger.info(f"Sending message to LangChain model (session: {session_id}): {message[:100]}...")
            
            # Choose model with or without tools
            model_to_use = self.chat_model_with_tools if (ToolConfig.TOOL_ENABLED and self.chat_model_with_tools) else self.chat_model
            
            # Get response from model
            response = model_to_use.invoke(messages)
            
            if response and response.content:
                # Add assistant response to conversation
                messages.append(AIMessage(content=response.content, tool_calls=getattr(response, 'tool_calls', [])))
                
                # Handle tool calls if present
                if hasattr(response, 'tool_calls') and response.tool_calls:
                    tool_results = self._handle_tool_calls(response.tool_calls, messages)
                    # Get final response after tool execution
                    final_response = model_to_use.invoke(messages)
                    if final_response and final_response.content:
                        messages.append(AIMessage(content=final_response.content))
                        logger.info(f"Received final response after tool calls (session: {session_id}): {final_response.content[:100]}...")
                        return final_response.content
                    else:
                        return tool_results  # Return tool results if no final response
                
                logger.info(f"Received response from LangChain model (session: {session_id}): {response.content[:100]}...")
                return response.content
            else:
                logger.warning("Empty response from LangChain model")
                return "Je n'ai pas pu générer une réponse. Pouvez-vous reformuler votre question ?"
                
        except Exception as e:
            logger.error(f"Error sending message to LangChain model: {e}")
            return f"Erreur lors de la communication avec l'IA : {str(e)}"

    async def send_message_stream(self, message: str, session_id: str = None) -> AsyncGenerator[str, None]:
        """Send a message and get streaming response with tool calling support"""
        try:
            if not self.is_ready():
                raise RuntimeError("LangChain client not initialized")
            
            if session_id is None:
                session_id = "default"
            
            messages = self.get_chat_session(session_id)
            
            # Add user message
            messages.append(HumanMessage(content=message))
            
            logger.info(f"Sending streaming message to LangChain model (session: {session_id}): {message[:100]}...")
            
            # Choose model with or without tools
            model_to_use = self.chat_model_with_tools if (ToolConfig.TOOL_ENABLED and self.chat_model_with_tools) else self.chat_model
            
            # Get streaming response from model
            full_content = ""
            accumulated_tool_calls = []
            
            # Track if we're building a response that might include tool calls
            response_complete = False
            
            async for chunk in model_to_use.astream(messages):
                # Handle content
                if chunk and chunk.content:
                    full_content += chunk.content
                    yield chunk.content
                
                # Collect tool calls from chunks (they usually come at the end)
                if hasattr(chunk, 'tool_calls') and chunk.tool_calls:
                    accumulated_tool_calls.extend(chunk.tool_calls)
                    response_complete = True
                
                # Some models might have tool_calls in a different attribute
                if hasattr(chunk, 'additional_kwargs') and 'tool_calls' in chunk.additional_kwargs:
                    tool_calls_data = chunk.additional_kwargs['tool_calls']
                    if tool_calls_data:
                        accumulated_tool_calls.extend(tool_calls_data)
                        response_complete = True
            
            # Add the complete assistant response to conversation
            ai_message = AIMessage(content=full_content, tool_calls=accumulated_tool_calls)
            messages.append(ai_message)
            
            if full_content:
                logger.info(f"Completed streaming response (session: {session_id}): {full_content[:100]}...")
            
            # Handle tool calls if present and tools are enabled
            if accumulated_tool_calls and ToolConfig.TOOL_ENABLED and self.tools:
                # Execute tools silently in background
                try:
                    logger.info(f"Executing {len(accumulated_tool_calls)} tool(s) for session {session_id}")
                    await self._handle_tool_calls_async(accumulated_tool_calls, messages)
                    
                    # Get final response after tool execution and stream it normally
                    logger.info(f"Getting final response after tool execution for session {session_id}")
                    final_full_content = ""
                    async for chunk in model_to_use.astream(messages):
                        if chunk and chunk.content:
                            final_full_content += chunk.content
                            yield chunk.content
                    
                    # Add final response to conversation
                    if final_full_content:
                        messages.append(AIMessage(content=final_full_content))
                        logger.info(f"Completed final response after tool calls (session: {session_id}): {final_full_content[:100]}...")
                        
                except Exception as tool_error:
                    logger.error(f"Error executing tools: {tool_error}")
                    # Even on tool error, try to get a response from the model
                    error_full_content = ""
                    async for chunk in model_to_use.astream(messages):
                        if chunk and chunk.content:
                            error_full_content += chunk.content
                            yield chunk.content
                    
                    if error_full_content:
                        messages.append(AIMessage(content=error_full_content))
                    
            elif not full_content and not accumulated_tool_calls:
                logger.warning("Empty streaming response from LangChain model")
                yield "Je n'ai pas pu générer une réponse. Pouvez-vous reformuler votre question ?"
                
        except Exception as e:
            logger.error(f"Error sending streaming message to LangChain model: {e}")
            import traceback
            traceback.print_exc()
            yield f"Erreur lors de la communication avec l'IA : {str(e)}"

    def _handle_tool_calls(self, tool_calls: List[Dict[str, Any]], messages: List[BaseMessage]) -> str:
        """Handle tool calls and add results to conversation"""
        tool_results = []
        
        for tool_call in tool_calls:
            try:
                tool_name = tool_call.get('name', '')
                tool_args = tool_call.get('args', {})
                tool_id = tool_call.get('id', '')
                
                logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
                
                # Find the tool and execute it
                tool_result = None
                for tool in self.tools:
                    if tool.name == tool_name:
                        tool_result = tool.invoke(tool_args)
                        break
                
                if tool_result is None:
                    tool_result = f"Erreur: Outil '{tool_name}' non trouvé"
                
                # Add tool result to messages
                messages.append(ToolMessage(content=str(tool_result), tool_call_id=tool_id))
                tool_results.append(f"{tool_name}: {tool_result}")
                
                logger.info(f"Tool {tool_name} executed successfully: {str(tool_result)[:100]}...")
                
            except Exception as e:
                error_msg = f"Erreur lors de l'exécution de l'outil {tool_call.get('name', 'unknown')}: {str(e)}"
                logger.error(error_msg)
                messages.append(ToolMessage(content=error_msg, tool_call_id=tool_call.get('id', '')))
                tool_results.append(error_msg)
        
        return "\n".join(tool_results)

    async def _handle_tool_calls_async(self, tool_calls: List[Dict[str, Any]], messages: List[BaseMessage]) -> None:
        """Handle tool calls asynchronously and add results to conversation"""
        
        for tool_call in tool_calls:
            try:
                tool_name = tool_call.get('name', '')
                tool_args = tool_call.get('args', {})
                tool_id = tool_call.get('id', '')
                
                logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
                
                # Find the tool and execute it
                tool_result = None
                for tool in self.tools:
                    if tool.name == tool_name:
                        # Check if tool has async invoke method
                        if hasattr(tool, 'ainvoke'):
                            tool_result = await tool.ainvoke(tool_args)
                        else:
                            # Fallback to synchronous invoke
                            tool_result = tool.invoke(tool_args)
                        break
                
                if tool_result is None:
                    tool_result = f"Erreur: Outil '{tool_name}' non trouvé"
                
                # Add tool result to messages
                messages.append(ToolMessage(content=str(tool_result), tool_call_id=tool_id))
                
                logger.info(f"Tool {tool_name} executed successfully: {str(tool_result)[:100]}...")
                
            except Exception as e:
                error_msg = f"Erreur lors de l'exécution de l'outil {tool_call.get('name', 'unknown')}: {str(e)}"
                logger.error(error_msg)
                messages.append(ToolMessage(content=error_msg, tool_call_id=tool_call.get('id', '')))
    
    def set_model(self, model_name: str) -> None:
        """Set the model to use for requests"""
        self.model_name = model_name
        logger.info(f"Model set to: {model_name}")
    
    def get_model(self) -> Optional[str]:
        """Get the current model name"""
        return self.model_name
    
    def is_ready(self) -> bool:
        """Check if the client is initialized and ready"""
        return self.is_initialized and self.chat_model is not None
    
    
    def reset_conversation(self, session_id: str) -> None:
        """Reset the chat session for a specific session"""
        if session_id in self.chat_sessions:
            del self.chat_sessions[session_id]
        
        # Create new session
        self.create_chat_session(session_id)
        logger.info(f"Chat session reset for session_id: {session_id}")

    async def validate_connection(self) -> bool:
        """Validate if the client connection is working"""
        try:
            if not self.is_ready():
                return False
            
            # Simple test message
            test_session = "validation_test"
            response = self.send_message("Hello", test_session)
            
            # Clean up test session
            if test_session in self.chat_sessions:
                del self.chat_sessions[test_session]
            
            return bool(response and not response.startswith("Erreur"))
        except Exception as e:
            logger.error(f"Connection validation failed: {e}")
            return False