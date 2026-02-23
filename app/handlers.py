from fastapi import WebSocket
import logging

from app.protocol import WSMessage, MessageType, VotePayload, AuthPayload, CreatePollPayload
from app.store import PollStore
from app.auth import UserStore        # NEW: we now depend on auth too
from app.connection_manager import ConnectionManager

logger = logging.getLogger(__name__)

authenticated_clients: dict[WebSocket, str] = {}  # websocket → username


async def handle_message(
    raw: str,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,       # NEW: passed from main.py
    manager: ConnectionManager,
):
    """Entry point for all incoming WebSocket messages."""

    try:
        message = WSMessage.from_raw(raw)
    except Exception as e:
        logger.warning(f"Invalid message received: {e}")
        error = WSMessage.create(MessageType.ERROR, {
            "message": "Invalid message format. Expected JSON with 'type' and 'payload'."
        })
        await manager.send_to(websocket, error)
        return

    router = {
        MessageType.JOIN:        _handle_join,
        MessageType.VOTE:        _handle_vote,
        MessageType.REGISTER:    _handle_register,      # NEW
        MessageType.LOGIN:       _handle_login,          # NEW
        MessageType.CREATE_POLL: _handle_create_poll,    # NEW
    }

    handler = router.get(message.type)

    if not handler:
        error = WSMessage.create(MessageType.ERROR, {
            "message": f"Unknown message type: '{message.type}'"
        })
        await manager.send_to(websocket, error)
        return

    await handler(message, websocket, store, user_store, manager)


async def _handle_join(
    message: WSMessage,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,       # Added but not used here — uniform signature
    manager: ConnectionManager,
):
    polls = await store.get_all_polls()

    response = WSMessage.create(
        MessageType.POLL_STATE,
        {"polls": [poll.model_dump() for poll in polls]}
    )
    await manager.send_to(websocket, response)


async def _handle_vote(
    message: WSMessage,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,
    manager: ConnectionManager,
):
    """Client submitted a vote."""
    try:
        vote = VotePayload(**message.payload)
    except Exception as e:
        error = WSMessage.create(MessageType.ERROR, {
            "message": f"Invalid vote payload: {e}"
        })
        await manager.send_to(websocket, error)
        return

    success, msg = await store.register_vote(vote)

    if not success:
        error = WSMessage.create(MessageType.ERROR, {"message": msg})
        await manager.send_to(websocket, error)
        return

    polls = await store.get_all_polls()
    state_msg = WSMessage.create(
        MessageType.POLL_STATE,
        {"polls": [poll.model_dump() for poll in polls]}
    )
    await manager.broadcast(state_msg)
    logger.info(f"Vote registered: poll={vote.poll_id} option={vote.option_id}")


async def _handle_register(
    message: WSMessage,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,
    manager: ConnectionManager,
):
    try:
        auth = AuthPayload(**message.payload)
    except Exception as e:
        error = WSMessage.create(MessageType.ERROR, {
            "message": f"Invalid register payload: {e}"
        })
        await manager.send_to(websocket, error)
        return

    success, msg, token = await user_store.register(auth.username, auth.password)

    if not success:
        error = WSMessage.create(MessageType.ERROR, {"message": msg})
        await manager.send_to(websocket, error)
        return

    authenticated_clients[websocket] = auth.username

    response = WSMessage.create(MessageType.AUTH_SUCCESS, {
        "message": msg,
        "token": token,
        "username": auth.username,
    })
    await manager.send_to(websocket, response)
    logger.info(f"User registered: {auth.username}")


async def _handle_login(
    message: WSMessage,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,
    manager: ConnectionManager,
):

    try:
        auth = AuthPayload(**message.payload)
    except Exception as e:
        error = WSMessage.create(MessageType.ERROR, {
            "message": f"Invalid login payload: {e}"
        })
        await manager.send_to(websocket, error)
        return

    success, msg, token = await user_store.login(auth.username, auth.password)

    if not success:
        error = WSMessage.create(MessageType.ERROR, {"message": msg})
        await manager.send_to(websocket, error)
        return

    authenticated_clients[websocket] = auth.username

    response = WSMessage.create(MessageType.AUTH_SUCCESS, {
        "message": msg,
        "token": token,
        "username": auth.username,
    })
    await manager.send_to(websocket, response)
    logger.info(f"User logged in: {auth.username}")


async def _handle_create_poll(
    message: WSMessage,
    websocket: WebSocket,
    store: PollStore,
    user_store: UserStore,
    manager: ConnectionManager,
):
    username = authenticated_clients.get(websocket)
    if not username:
        error = WSMessage.create(MessageType.ERROR, {
            "message": "You must be logged in to create a poll"
        })
        await manager.send_to(websocket, error)
        return

    try:
        poll_data = CreatePollPayload(**message.payload)
    except Exception as e:
        error = WSMessage.create(MessageType.ERROR, {
            "message": f"Invalid poll payload: {e}"
        })
        await manager.send_to(websocket, error)
        return

    new_poll = await store.create_poll(poll_data, created_by=username)

    confirm = WSMessage.create(MessageType.POLL_CREATED, {
        "message": f"Poll '{new_poll.question}' created",
        "poll": new_poll.model_dump(),
    })
    await manager.send_to(websocket, confirm)

    polls = await store.get_all_polls()
    state_msg = WSMessage.create(
        MessageType.POLL_STATE,
        {"polls": [poll.model_dump() for poll in polls]}
    )
    await manager.broadcast(state_msg)
    logger.info(f"Poll created by {username}: {new_poll.question}")


def remove_authenticated_client(websocket: WebSocket):
    """Remove websocket from authenticated tracking on disconnect."""
    authenticated_clients.pop(websocket, None)