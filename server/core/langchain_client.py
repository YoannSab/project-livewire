"""
LangChain-based client implementation for model-agnostic architecture
"""

import os
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langchain_core.language_models import BaseChatModel
from config.config import api_config

logger = logging.getLogger(__name__)

class LangChainClient(ABC):
    """Abstract base class for LangChain-based AI clients"""
    
    def __init__(self, **kwargs):
        """Initialize the client with optional parameters"""
        self.config = kwargs
        self.model_name = None
        self.chat_model: Optional[BaseChatModel] = None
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
            self.is_initialized = True
            logger.info(f"LangChain client initialized successfully with model: {self.model_name}")
        except Exception as e:
            logger.error(f"Error initializing LangChain client: {str(e)}")
            raise

    def _load_system_instructions(self) -> str:
        """Load system instructions from file"""
        try:
            if api_config.instructions_file and os.path.isfile(api_config.instructions_file):
                with open(api_config.instructions_file, 'r', encoding='utf-8') as f:
                    instructions = f.read().strip()
                    logger.info(f"Loaded system instructions from {api_config.instructions_file}")
                    return instructions
            else:
                logger.warning("Instructions file not found or not specified, using default instructions")
                return "You are a helpful AI assistant."
        except Exception as e:
            logger.warning(f"Failed to load system instructions: {e}")
            return "You are a helpful AI assistant."
    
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
        """Send a message and get response"""
        try:
            if not self.is_ready():
                raise RuntimeError("LangChain client not initialized")
            
            if session_id is None:
                session_id = "default"
            
            messages = self.get_chat_session(session_id)
            
            # Add user message
            messages.append(HumanMessage(content=message))
            
            logger.info(f"Sending message to LangChain model (session: {session_id}): {message[:100]}...")
            
            # Get response from model
            response = self.chat_model.invoke(messages)
            
            if response and response.content:
                # Add assistant response to conversation
                messages.append(AIMessage(content=response.content))
                
                logger.info(f"Received response from LangChain model (session: {session_id}): {response.content[:100]}...")
                return response.content
            else:
                logger.warning("Empty response from LangChain model")
                return "Je n'ai pas pu générer une réponse. Pouvez-vous reformuler votre question ?"
                
        except Exception as e:
            logger.error(f"Error sending message to LangChain model: {e}")
            return f"Erreur lors de la communication avec l'IA : {str(e)}"
    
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