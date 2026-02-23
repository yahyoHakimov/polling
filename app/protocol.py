from enum import Enum
from pydantic import BaseModel, Field
import time

class MessageType(str, Enum):
    """Every validate message type in the system. No expectations."""

    JOIN = "JOIN"
    VOTE = "VOTE"

    REGISTER = "REGISTER"
    LOGIN = "LOGIN"
    AUTH_SUCCESS = "AUTH_SUCCESS"
    
    CREATE_POLL = "CREATE_POLL"
    POLL_CREATED = "POLL_CREATED"

    ERROR = "ERROR"
    POLL_STATE = "POLL_STATE"
    CLIENT_COUNT="CLIENT_COUNT"

#I created one authpayload, because both login and register has the same field
class AuthPayload(BaseModel):
    username: str
    password: str

class CreatePollPayload(BaseModel):
    question: str
    options: list[str]

class VotePayload(BaseModel):
    """What client sends when voting"""
    poll_id: str
    option_id: str
    client_id: str

class PollOption(BaseModel):
    """Single option within a poll"""
    id: str
    text: str
    votes: int = 0

class PollState(BaseModel):
    """Complete state of a poll. That is what gets broadcast to all clients."""
    id: str
    question: str
    options: list[PollOption]
    total_votes: int = 0
    created_by: str = ""

class WSMessage(BaseModel):
    type: MessageType
    payload: dict = {}
    ts: float = Field(default_factory=time.time)

    @staticmethod
    def create(msg_type: MessageType, payload: dict = {}) -> "WSMessage":
        return WSMessage(type=msg_type, payload=payload)
    
    def to_json(self) -> str:
        return self.model_dump_json()

    @staticmethod
    def from_raw(raw: str) -> "WSMessage":
        """Parse incoming WebSocket text into a typed message."""
        return WSMessage.model_validate_json(raw)