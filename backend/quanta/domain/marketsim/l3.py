"""The L3 view of a stored simulation: every resting order of the top levels, with its
queue position, rebuilt on demand from the book's event log (docs/MARKET_SIMULATOR.md,
"L3").

Why rebuild rather than store. The default simulation's log is about 780 KB raw and
about 60 KB compressed, and `Book.load` replays it in about a millisecond; order-level
snapshots of the top five levels at every snapshot would be about 1.3 MB, three times
the rest of the result. So the stored result keeps the log, compressed, and each
snapshot keeps the number of book events before it: the L3 at a snapshot is the book
rebuilt from that prefix of the log. The packed log counts toward the owner's storage
quota with the rest of the stored file.

Privacy. The view shows every order's owner, price, side and queue position, as the
teaching view the PRD asks for, but not what a market-by-order feed would hide:
another participant's hidden order (a hidden order or a midpoint peg) shows as hidden,
with no quantity, and an iceberg shows only its displayed slice. The scripted user's
own orders show in full.
"""

from __future__ import annotations

import base64
import hashlib
import zlib

from quanta.domain.marketsim.config import ORDER_TYPES
from quanta.engine.orderbook import Book, Side, decode_log, encode_log

MAX_LEVELS = 20
CALL_PHASES = ("pre_open", "auction", "closing_auction")
TYPE_NAMES = {code: name for name, code in ORDER_TYPES.items()}


def pack(log: bytes) -> dict:
    """The log as the stored result keeps it, outside the result digest: compressed
    bytes are not stable across zlib versions, the log's SHA-256 is."""
    return {"encoding": "zlib+base64", "data": base64.b64encode(zlib.compress(log, 9)).decode()}


def unpack(packed: dict, sha256: str) -> bytes:
    if packed.get("encoding") != "zlib+base64":
        raise ValueError("unknown book log encoding")
    log = zlib.decompress(base64.b64decode(packed["data"]))
    if hashlib.sha256(log).hexdigest() != sha256:
        raise ValueError("the stored book log does not match its digest")
    return log


def book_at(log: bytes, events: int) -> Book:
    """The book after the log's first `events` events."""
    settings, decoded = decode_log(log)
    prefix = encode_log(
        settings["tick_size"],
        settings["lot_size"],
        settings["matching"],
        decoded[:events],
        settings["self_trade"],
    )
    return Book.load(prefix)


def unavailable(note: str) -> dict:
    return {"available": False, "note": note, "orders": [], "waiting": []}


def view(result: dict, config: dict, log: bytes, index: int, levels: int) -> dict:
    """The L3 at snapshot `index`: the top `levels` price levels a side, and the
    scripted user's orders wherever they are."""
    columns = result["snapshots"]["columns"]
    snapshot = dict(zip(columns, result["snapshots"]["rows"][index], strict=True))
    head = {
        "available": True,
        "index": index,
        "time_ms": snapshot["time_ms"],
        "phase": snapshot["phase"],
        "book_events": snapshot["book_events"],
        "levels": levels,
    }
    if snapshot["phase"] in CALL_PHASES:
        return head | {
            "note": "In a call auction the orders wait in the call, not in the book; "
            "the L2 snapshot shows the call's priced orders.",
            "orders": [],
            "waiting": [],
        }
    names = [agent["name"] for agent in config["agents"]]
    user = result.get("user")
    if user:
        names.append(user["name"])
    refs = {}
    for order in user["orders"] if user else []:
        for order_id in order["order_ids"]:
            refs[order_id] = order["ref"]
    user_participant = user["participant"] if user else None
    book = book_at(log, snapshot["book_events"])
    rows, seen = [], {Side.BUY: [], Side.SELL: []}
    for order in book.orders():
        prices = seen[order.side]
        if not prices or prices[-1] != order.price:
            prices.append(order.price)
        level = len(prices) - 1
        mine = order.participant == user_participant
        if level >= levels and not mine:
            continue
        hidden = order.visible == 0
        rows.append(
            {
                "side": "buy" if order.side == Side.BUY else "sell",
                "level": level,
                "price": order.price,
                "position": order.position,
                "order_id": order.order_id,
                "agent": order.participant - 1,
                "name": names[order.participant - 1],
                "type": TYPE_NAMES[order.type],
                "visible": order.visible,
                # What another participant cannot see is not sent: a hidden order's
                # size, an iceberg's reserve.
                "quantity": order.quantity if mine else (None if hidden else order.visible),
                "hidden": hidden,
                "mine": mine,
                "ref": refs.get(order.order_id) if mine else None,
                "beyond": level >= levels,
            }
        )
    waiting = [
        {
            "order_id": order.order_id,
            "ref": refs.get(order.order_id),
            "side": "buy" if order.side == Side.BUY else "sell",
            "type": TYPE_NAMES[order.type],
            "price": order.price,
            "stop_price": order.stop_price,
            "quantity": order.quantity,
        }
        for order in book.stops()
        if order.participant == user_participant
    ]
    return head | {"orders": rows, "waiting": waiting}
