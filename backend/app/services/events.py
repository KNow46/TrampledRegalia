"""Live changes of a world, sent to the players watching it (server-sent events).

The events themselves are in app/schemas/events.py.

Subscribers are kept in memory, so this works with ONE server process. With more of them,
publish would have to go through something they share, e.g. Redis.
"""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator, Collection, Iterator
from contextlib import contextmanager

from app.schemas.events import WorldEvent

HEARTBEAT_SECONDS = 20  # keeps proxies from closing a quiet connection
# The client reconnects afterwards, which checks its login and ownership again.
STREAM_SECONDS = 300
QUEUE_SIZE = 100

# World id -> the queue of each open stream and the player reading it.
_subscribers: defaultdict[int, dict[asyncio.Queue, int]] = defaultdict(dict)


@contextmanager
def _subscribe(world_id: int, player_id: int) -> Iterator[asyncio.Queue]:
    queue: asyncio.Queue = asyncio.Queue(QUEUE_SIZE)
    _subscribers[world_id][queue] = player_id
    try:
        yield queue
    finally:
        del _subscribers[world_id][queue]
        if not _subscribers[world_id]:
            del _subscribers[world_id]


def publish(world_id: int, event: WorldEvent, player_ids: Collection[int] | None = None) -> None:
    """Send to everybody in the world, or only to `player_ids` if the event is not for all eyes.

    Call it after the commit, so that nobody hears about something that was rolled back.
    """
    for queue, player_id in _subscribers.get(world_id, {}).items():
        if player_ids is not None and player_id not in player_ids:
            continue
        if queue.full():
            # Too slow to keep up: end the stream, the client reconnects and loads the map again.
            while not queue.empty():
                queue.get_nowait()
            queue.put_nowait(None)
        else:
            queue.put_nowait(event)


async def stream(world_id: int, player_id: int) -> AsyncIterator[str]:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + STREAM_SECONDS
    with _subscribe(world_id, player_id) as queue:
        # Sent once subscribed: what the client loads after this cannot miss a change.
        yield ": connected\n\n"
        while (left := deadline - loop.time()) > 0:
            try:
                event = await asyncio.wait_for(queue.get(), min(HEARTBEAT_SECONDS, left))
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if event is None:
                return
            yield f"data: {event.model_dump_json()}\n\n"
