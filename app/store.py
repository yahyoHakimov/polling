from abc import ABC, abstractmethod
from typing import Optional
import asyncio
import uuid                    # FIX 1: was missing
from app.protocol import PollState, PollOption, VotePayload, CreatePollPayload


class PollStore(ABC):

    @abstractmethod
    async def get_poll(self, poll_id: str) -> Optional[PollState]:
        ...

    @abstractmethod
    async def get_all_polls(self) -> list[PollState]:   # FIX 2: was missing from abstract
        ...

    @abstractmethod
    async def register_vote(self, vote: VotePayload) -> tuple[bool, str]:
        ...
    
    @abstractmethod
    async def create_poll(self, poll: CreatePollPayload, created_by: str):
        ...


class InMemoryPollStore(PollStore):

    def __init__(self):
        self._polls: dict[str, PollState] = {}
        self._voters: dict[str, set[str]] = {}
        self._lock = asyncio.Lock()
        self._seed()
    
    def _seed(self):
        poll = PollState(
            id="default",
            question="Best backend framework for real-time apps?",
            options=[
                PollOption(id="opt-0", text="FastAPI (Python)"),
                PollOption(id="opt-1", text="Express + Socket.IO (Node)"),
                PollOption(id="opt-2", text="Phoenix (Elixir)"),
                PollOption(id="opt-3", text="Go + Gorilla WS"),
            ],
            created_by="system"
        )
        self._polls[poll.id] = poll
        self._voters[poll.id] = set()

    async def create_poll(self, poll: CreatePollPayload, created_by: str) -> Optional[PollState]:
        async with self._lock:
            new_poll = PollState(                          # FIX 3: indentation — inside lock
                id=str(uuid.uuid4())[:8],
                question=poll.question,
                options=[
                    PollOption(id=f"opt-{i}", text=text)
                    for i, text in enumerate(poll.options)
                ],
                created_by=created_by
            )
            self._polls[new_poll.id] = new_poll            # FIX 4: was 'createPoll'
            self._voters[new_poll.id] = set()              # FIX 3: inside lock
            return new_poll                                 # FIX 3: inside lock
    
    async def get_all_polls(self) -> list[PollState]:      # FIX 5: pools → polls
        return list(self._polls.values())

    async def get_poll(self, poll_id: str) -> Optional[PollState]:
        return self._polls.get(poll_id)
    
    async def register_vote(self, vote: VotePayload) -> tuple[bool, str]:
        async with self._lock:
            poll = self._polls.get(vote.poll_id)
            if not poll:
                return False, f"Poll '{vote.poll_id}' not found"
            
            if vote.client_id in self._voters.get(vote.poll_id, set()):
                return False, "You have already voted"

            target = None
            for opt in poll.options:
                if opt.id == vote.option_id:
                    target = opt
                    break
                
            if not target:
                return False, f"Option '{vote.option_id}' not found"
            
            target.votes += 1
            poll.total_votes += 1
            self._voters[vote.poll_id].add(vote.client_id)
            return True, "Vote registered"