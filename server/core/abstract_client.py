from abc import ABC, abstractmethod
import os
from typing import Any, Dict, List, Optional, Union
import logging
from config.config import api_config

logger = logging.getLogger(__name__)

class AbstractClient(ABC):
    """Abstract base class for AI clients (OpenAI, Gemini, etc.)"""
    
    def __init__(self, **kwargs):
        """Initialize the client with optional parameters"""
        self.config = kwargs
        self.model = None
        self.client = None
        self.is_initialized = False
        self.chat_sessions: Dict[str, Any] = {}  # session_id -> conversation/chat session
        self.system_instructions = self._load_system_instructions()

    @abstractmethod
    def initialize(self) -> None:
        """Initialize the client (async setup, authentication, etc.)"""
        pass
    
    @abstractmethod
    def send_message(self, message: str, session_id: str = None) -> str:
        """Send a message and get response"""
        pass
    
    @abstractmethod
    def create_chat_session(self, session_id: str) -> Any:
        """Create a new chat session for a given session ID"""
        pass
    
    @abstractmethod
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        pass


    def _load_system_instructions(self) -> str:
        """Load system instructions from file"""
        try:
            logger.debug(os.listdir('.'))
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
    
    def get_chat_session(self, session_id: str) -> Any:
        """Get existing chat session or create new one"""
        if session_id not in self.chat_sessions:
            return self.create_chat_session(session_id)
        return self.chat_sessions[session_id]
    
    def set_model(self, model_name: str) -> None:
        """Set the model to use for requests"""
        self.model = model_name
        logger.info(f"Model set to: {model_name}")
    
    def get_model(self) -> Optional[str]:
        """Get the current model name"""
        return self.model
    
    def is_ready(self) -> bool:
        """Check if the client is initialized and ready"""
        return self.is_initialized and self.client is not None
    
    def reset_conversation(self, session_id: str) -> None:
        """Reset the chat session for a specific session"""
        if session_id in self.chat_sessions:
            del self.chat_sessions[session_id]
        
        # Create new session
        self.create_chat_session(session_id)
        logger.info(f"Chat session reset for session_id: {session_id}")