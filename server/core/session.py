"""
Session management with global client singleton pattern
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, AsyncGenerator
import asyncio
import uuid
import logging
from config.config import ClientType
from .client_manager import client_manager

logger = logging.getLogger(__name__)

@dataclass
class SessionState:
    """Tracks the state of a client session"""
    session_id: str = ""
    current_task: Optional[asyncio.Task] = None
    conversation_history: List[Dict[str, Any]] = field(default_factory=list)
    client_type: ClientType = ClientType.GEMINI  # Which client type this session uses
    created_at: float = field(default_factory=lambda: asyncio.get_event_loop().time())
    last_activity: float = field(default_factory=lambda: asyncio.get_event_loop().time())
    
    def update_activity(self):
        """Update the last activity timestamp"""
        self.last_activity = asyncio.get_event_loop().time()
    
    def add_to_history(self, message_type: str, content: str, metadata: Dict[str, Any] = None):
        """Add a message to the conversation history"""
        history_entry = {
            "type": message_type,
            "content": content,
            "timestamp": asyncio.get_event_loop().time(),
            "metadata": metadata or {}
        }
        self.conversation_history.append(history_entry)
        self.update_activity()
    
    def get_conversation_summary(self) -> Dict[str, Any]:
        """Get a summary of the conversation"""
        return {
            "session_id": self.session_id,
            "client_type": self.client_type,
            "message_count": len(self.conversation_history),
            "created_at": self.created_at,
            "last_activity": self.last_activity,
            "duration": self.last_activity - self.created_at
        }
    
    def send_message(self, message: str) -> str:
        """Send a message using the global client"""        
        try:
            # Get the singleton client for this session's type
            client = client_manager.get_client(self.client_type)

            if not client or not client.is_ready():
                return "Erreur: Client IA non disponible"
            
            response = client.send_message(message, self.session_id)
            self.add_to_history("user", message)
            self.add_to_history("assistant", response)
            return response
            
        except Exception as e:
            logger.error(f"Error sending message in session {self.session_id}: {e}")
            import traceback
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
            return f"Erreur lors de l'envoi du message: {str(e)}"
    
    async def send_message_stream(self, message: str) -> AsyncGenerator[str, None]:
        """Send a message using the global client and get streaming response"""        
        try:
            # Get the singleton client for this session's type
            client = client_manager.get_client(self.client_type)

            if not client or not client.is_ready():
                yield "Erreur: Client IA non disponible"
                return
            
            # Add user message to history
            self.add_to_history("user", message)
            
            # Stream response
            full_response = ""
            async for chunk in client.send_message_stream(message, self.session_id):
                full_response += chunk
                yield chunk
            
            # Add complete response to history
            if full_response:
                self.add_to_history("assistant", full_response)
            
        except Exception as e:
            logger.error(f"Error sending streaming message in session {self.session_id}: {e}")
            import traceback
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
            yield f"Erreur lors de l'envoi du message: {str(e)}"
    
    def reset_conversation(self):
        """Reset the conversation for this session"""
        try:
            client = client_manager.get_client(self.client_type)
            if client:
                client.reset_conversation(self.session_id)
            self.conversation_history.clear()
            logger.info(f"Conversation reset for session {self.session_id}")
        except Exception as e:
            logger.error(f"Error resetting conversation for session {self.session_id}: {e}")

# Global session storage
active_sessions: Dict[str, SessionState] = {}

def generate_session_id() -> str:
    """Generate a unique session ID"""
    return str(uuid.uuid4())

async def create_session(session_id: str = None, client_type: ClientType = ClientType.GEMINI) -> SessionState:
    """Create and store a new session (client is managed globally)"""
    
    if session_id is None:
        session_id = generate_session_id()
    
    # Create session without client (client is managed globally)
    session = SessionState(
        session_id=session_id,
        client_type=client_type
    )
    active_sessions[session_id] = session
    logger.info(f"Created new session: {session_id} with client type: {client_type}")
    return session

def get_session(session_id: str) -> Optional[SessionState]:
    """Get an existing session"""
    session = active_sessions.get(session_id)
    if session:
        session.update_activity()
    return session

def remove_session(session_id: str) -> None:
    """Remove a session"""
    if session_id in active_sessions:
        session = active_sessions[session_id]
        # Cancel any running tasks
        if session.current_task and not session.current_task.done():
            session.current_task.cancel()
        
        del active_sessions[session_id]
        logger.info(f"Removed session: {session_id}")


def get_session_stats() -> Dict[str, Any]:
    """Get statistics about all sessions"""
    if not active_sessions:
        return {
            "total_sessions": 0,
            "clients_in_use": {},
            "average_messages_per_session": 0
        }
    
    clients_count = {}
    total_messages = 0
    
    for session in active_sessions.values():
        client_type = session.client_type
        clients_count[client_type] = clients_count.get(client_type, 0) + 1
        total_messages += len(session.conversation_history)
    
    return {
        "total_sessions": len(active_sessions),
        "clients_in_use": clients_count,
        "average_messages_per_session": total_messages / len(active_sessions) if active_sessions else 0
    } 