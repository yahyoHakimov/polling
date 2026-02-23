from pydantic import BaseModel
from abc import ABC, abstractmethod
from typing import Optional
import asyncio
import bcrypt
import uuid

class User(BaseModel):
    username: str
    password_hash: str

class UserStore(ABC):

    @abstractmethod
    async def register(self, username: str, password: str) -> tuple[bool, str, Optional[str]]:
        """Return(success, message, token_or_none)"""
        ...
    
    @abstractmethod
    async def login(self, username: str, token: str) -> tuple[bool, str, Optional[str]]:
        """Return(success, message, token_or_none)"""
        ...
    
    @abstractmethod
    async def validate_token(self, token: str) -> Optional[str]:
        """"Returns username if token is valid"""
        ...
    

class InMemoryUserStore(UserStore):

    def __init__(self):
        self._users: dict[str, User] = {}
        self._tokens: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def register(self, username: str, password: str) -> str:
        async with self._lock:
            if username in self._users:
                return False, "Usename already taken", None

            password_hash = bcrypt.hashpw(
                password.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")
        
            user = User(username=username, password_hash=password_hash)
            self._users[username] = user

            token = str(uuid.uuid4())
            self._tokens[token] = username

            return True, "Registered successfully", token

    
    async def login(self, username: str, password: str) -> tuple[bool, str, Optional[str]]:
        async with self._lock:
            """Check username and give token if successfull"""
        
        user = self._users.get(username)

        if not user:
            return False, "User doesn't exists", None
        
        password_match = bcrypt.checkpw(
            password.encode("utf-8"),
            user.password_hash.encode("utf-8")
        )

        if not password_match:
            return False, "Wrong password", None
        
        token = str(uuid.uuid4())
        self._tokens[token] = username

        return True, "Login successfully", token
    
    async def validate_token(self, token: str) -> Optional[str]:
        """No lock needed"""
        return self._tokens.get(token)



    
