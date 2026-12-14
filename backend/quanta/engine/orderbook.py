"""The C++ limit order book and matching engine, through ctypes.

The rules are in docs/ORDER_BOOK.md. This module only moves records across the
boundary: events in, execution reports and the L1, L2 and L3 views out, and the
event log as bytes. Every record is a tuple of ints, so a book's output can be
compared, hashed and stored without conversion.

    book = Book(tick_size=1, lot_size=1, matching=Matching.PRO_RATA, self_trade=SelfTrade.NONE)
    book.submit(1, Side.BUY, OrderType.LIMIT, 100, price=10_000)
    reports = book.submit(2, Side.SELL, OrderType.MARKET, 40)
    log = book.save()            # bytes; Book.load(log) rebuilds the same book
"""

import ctypes
import struct
import weakref
from enum import IntEnum
from typing import NamedTuple

import numpy as np

from quanta.engine import EngineError, check, library

RULES_VERSION = 3  # 3: pegged orders
LOG_FORMAT = 2  # 2: the event's peg_offset
# 3: the header carries the self-trade prevention mode. Written only when the mode is
# on, so a book without it writes the same bytes as before.
LOG_FORMAT_STP = 3
LOG_MAGIC = b"QSBOOKLG"
MAX_PRICE = 1_000_000_000
MAX_QUANTITY = 1_000_000_000
# Fills one event may make; the aggressor that would make one more is cancelled
# with Reason.FILL_LIMIT (rules version 2).
MAX_FILLS = 10_000
# A primary peg's offset, in ticks either way (rules version 3).
MAX_PEG_OFFSET = 1_000_000
PRIORITY_LOST = 1


class Matching(IntEnum):
    PRICE_TIME = 0
    PRO_RATA = 1


class SelfTrade(IntEnum):
    """What happens when an aggressor would trade with its own participant's resting order."""

    NONE = 0
    CANCEL_NEWEST = 1  # cancel the aggressor's remainder
    CANCEL_OLDEST = 2  # cancel the resting order and keep matching
    CANCEL_BOTH = 3


class Side(IntEnum):
    BUY = 1
    SELL = 2


class OrderType(IntEnum):
    MARKET = 1
    LIMIT = 2
    IOC = 3
    FOK = 4
    POST_ONLY = 5
    STOP = 6
    STOP_LIMIT = 7
    ICEBERG = 8
    HIDDEN = 9
    PEG_PRIMARY = 10
    PEG_MIDPOINT = 11


class EventKind(IntEnum):
    SUBMIT = 1
    AMEND = 2
    CANCEL = 3


class ReportKind(IntEnum):
    ACCEPTED = 1
    REJECTED = 2
    FILL = 3
    CANCELLED = 4
    AMENDED = 5
    TRIGGERED = 6
    REPLENISHED = 7
    REPRICED = 8


class Reason(IntEnum):
    NONE = 0
    INVALID_EVENT = 1
    INVALID_SIDE = 2
    INVALID_TYPE = 3
    INVALID_PARTICIPANT = 4
    INVALID_QUANTITY = 5
    LOT_SIZE = 6
    INVALID_PRICE = 7
    TICK_SIZE = 8
    INVALID_STOP_PRICE = 9
    STOP_TICK_SIZE = 10
    INVALID_DISPLAY = 11
    POST_ONLY_WOULD_CROSS = 12
    UNKNOWN_ORDER = 13
    ORDER_CLOSED = 14
    NOT_AMENDABLE = 15
    INVALID_PEG_OFFSET = 16
    CANCEL_REQUESTED = 32
    UNFILLED_IOC = 33
    UNFILLED_MARKET = 34
    FOK_UNFILLABLE = 35
    FILL_LIMIT = 36
    SELF_TRADE = 37


# The records mirror the C structs field for field (all int64), in order.


class Event(NamedTuple):
    kind: int
    side: int = 0
    type: int = 0
    order_id: int = 0
    participant: int = 0
    price: int = 0
    stop_price: int = 0
    quantity: int = 0
    display: int = 0
    peg_offset: int = 0


class Report(NamedTuple):
    sequence: int
    event: int
    kind: int
    reason: int
    side: int
    flags: int
    order_id: int
    participant: int
    price: int
    quantity: int
    remaining: int
    resting_order: int
    resting_participant: int
    resting_remaining: int


class Top(NamedTuple):
    bid: int
    bid_quantity: int
    ask: int
    ask_quantity: int
    spread: int
    last_price: int
    last_quantity: int


class Level(NamedTuple):
    side: int
    price: int
    visible: int
    total: int
    orders: int


class Order(NamedTuple):
    order_id: int
    participant: int
    side: int
    type: int
    price: int
    stop_price: int
    quantity: int
    visible: int
    display: int
    filled: int
    priority: int
    position: int


class Account(NamedTuple):
    participant: int
    position: int
    cash: int
    bought: int
    sold: int


class Stats(NamedTuple):
    events: int
    reports: int
    last_reports: int
    bid_levels: int
    ask_levels: int
    orders: int
    stops: int
    accounts: int


def submit(participant, side, type, quantity, price=0, stop_price=0, display=0, peg_offset=0):
    """For a pegged order, `price` is its cap (0 for none) and `peg_offset` the
    primary peg's offset in ticks, positive being more aggressive."""
    return Event(
        EventKind.SUBMIT,
        side,
        type,
        0,
        participant,
        price,
        stop_price,
        quantity,
        display,
        peg_offset,
    )


def amend(order_id, price, quantity):
    """`quantity` is the new open quantity, not a new total."""
    return Event(EventKind.AMEND, order_id=order_id, price=price, quantity=quantity)


def cancel(order_id):
    return Event(EventKind.CANCEL, order_id=order_id)


def check_config(tick_size, lot_size, matching, self_trade=SelfTrade.NONE):
    for name, value, high in (
        ("tick_size", tick_size, MAX_PRICE),
        ("lot_size", lot_size, MAX_QUANTITY),
    ):
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= high:
            raise ValueError(f"{name} must be an integer from 1 to {high}")
    if matching not in (Matching.PRICE_TIME, Matching.PRO_RATA):
        raise ValueError("matching must be Matching.PRICE_TIME or Matching.PRO_RATA")
    if self_trade not in tuple(SelfTrade):
        raise ValueError("self_trade must be a SelfTrade mode")


_HEADER = struct.Struct("<8sIIqqqQ")  # format 2
_HEADER_STP = struct.Struct("<8sIIqqqqQ")  # format 3: the self-trade mode follows matching
_PREFIX = struct.Struct("<8sII")
_EVENT = struct.Struct("<10q")


def encode_log(tick_size, lot_size, matching, events, self_trade=SelfTrade.NONE):
    """The binary log of docs/ORDER_BOOK.md, for a configuration and its events."""
    if self_trade == SelfTrade.NONE:
        header = _HEADER.pack(
            LOG_MAGIC, LOG_FORMAT, RULES_VERSION, tick_size, lot_size, int(matching), len(events)
        )
    else:
        header = _HEADER_STP.pack(
            LOG_MAGIC,
            LOG_FORMAT_STP,
            RULES_VERSION,
            tick_size,
            lot_size,
            int(matching),
            int(self_trade),
            len(events),
        )
    return b"".join([header, *(_EVENT.pack(*event) for event in events)])


def decode_log(log):
    """The configuration and events in a log:
    ({tick_size, lot_size, matching, self_trade}, [Event])."""
    if len(log) < _HEADER.size:
        raise ValueError("not an order-book log")
    magic, form, rules = _PREFIX.unpack_from(log)
    if magic != LOG_MAGIC:
        raise ValueError("not an order-book log")
    if form not in (LOG_FORMAT, LOG_FORMAT_STP) or rules != RULES_VERSION:
        raise ValueError(
            f"log format {form}, rules {rules}; this engine reads formats {LOG_FORMAT} and "
            f"{LOG_FORMAT_STP}, rules {RULES_VERSION}"
        )
    if form == LOG_FORMAT:
        header = _HEADER
        _, _, _, tick, lot, matching, count = header.unpack_from(log)
        self_trade = SelfTrade.NONE
    else:
        header = _HEADER_STP
        if len(log) < header.size:
            raise ValueError("the order-book log's header is truncated")
        _, _, _, tick, lot, matching, self_trade, count = header.unpack_from(log)
        if self_trade == SelfTrade.NONE:
            raise ValueError("a format-3 order-book log must carry a self-trade mode")
    if len(log) != header.size + _EVENT.size * count:
        raise ValueError("the order-book log's length does not match its event count")
    events = [Event(*_EVENT.unpack_from(log, header.size + _EVENT.size * n)) for n in range(count)]
    settings = {"tick_size": tick, "lot_size": lot, "matching": matching, "self_trade": self_trade}
    return settings, events


class Book:
    """One order book in the C++ engine. Not safe to share across threads."""

    def __init__(
        self, tick_size=1, lot_size=1, matching=Matching.PRICE_TIME, self_trade=SelfTrade.NONE
    ):
        check_config(tick_size, lot_size, matching, self_trade)
        config = (ctypes.c_int64 * 4)(tick_size, lot_size, int(matching), int(self_trade))
        handle = ctypes.c_void_p()
        check(library().qs_book_create(config, ctypes.byref(handle)))
        self._own(handle)

    def _own(self, handle):
        self._handle = handle
        self._finalizer = weakref.finalize(self, library().qs_book_destroy, handle)

    @classmethod
    def load(cls, log):
        """A new book that replays a saved log. Refuses a log of other rules or a corrupt one."""
        log = bytes(log)
        buffer = ctypes.create_string_buffer(log, len(log))
        handle = ctypes.c_void_p()
        try:
            check(library().qs_book_load(buffer, len(log), ctypes.byref(handle)))
        except EngineError as error:
            raise ValueError(str(error)) from None
        book = cls.__new__(cls)
        book._own(handle)
        return book

    def close(self):
        self._finalizer()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _live(self):
        if not self._finalizer.alive:
            raise ValueError("the order book is closed")
        return self._handle

    def _rows(self, name, record, count=None):
        function = getattr(library(), name)
        size = ctypes.c_int64()
        handle = self._live()
        if count is None:
            check(function(handle, None, 0, ctypes.byref(size)))
            count = size.value
        if count == 0:
            return []
        rows = np.empty((count, len(record._fields)), dtype=np.int64)
        check(function(handle, rows.ctypes.data, count, ctypes.byref(size)))
        return [record._make(row) for row in rows.tolist()]

    def _one(self, name, record):
        row = np.empty(len(record._fields), dtype=np.int64)
        check(getattr(library(), name)(self._live(), row.ctypes.data))
        return record._make(row.tolist())

    # -- events

    def apply(self, event):
        """Applies one event and returns its reports, in order."""
        fields = (ctypes.c_int64 * len(Event._fields))(*event)
        sequence, count = ctypes.c_int64(), ctypes.c_int64()
        check(
            library().qs_book_apply(
                self._live(), fields, ctypes.byref(sequence), ctypes.byref(count)
            )
        )
        return self._rows("qs_book_reports", Report, count.value)

    def submit(
        self, participant, side, type, quantity, price=0, stop_price=0, display=0, peg_offset=0
    ):
        return self.apply(
            submit(participant, side, type, quantity, price, stop_price, display, peg_offset)
        )

    def amend(self, order_id, price, quantity):
        return self.apply(amend(order_id, price, quantity))

    def cancel(self, order_id):
        return self.apply(cancel(order_id))

    # -- views

    def top(self):
        """L1: best displayed bid and ask, spread and last trade; 0 means none."""
        return self._one("qs_book_l1", Top)

    def depth(self, public=False):
        """L2, bids best first then asks. `public` keeps only what a feed would show."""
        if not public:
            return self._rows("qs_book_l2", Level)
        levels = {}
        for order in self.orders(public=True):
            key = (order.side, order.price)
            visible, count = levels.get(key, (0, 0))
            levels[key] = (visible + order.visible, count + 1)
        return [
            Level(side, price, visible, visible, count)
            for (side, price), (visible, count) in levels.items()
        ]

    def orders(self, public=False):
        """L3: every resting order in priority order, with its queue position.

        `public` is the market-by-order feed: displayed orders only, showing only
        their displayed quantity and not their owner, reserve or fills.
        """
        orders = self._rows("qs_book_l3", Order)
        if not public:
            return orders
        return [
            order._replace(participant=0, quantity=order.visible, display=0, filled=0)
            for order in orders
            if order.visible > 0
        ]

    def stops(self):
        """Waiting orders, in id order (position -1): stops not yet triggered and
        pegged orders without a price (price 0)."""
        return self._rows("qs_book_stops", Order)

    def accounts(self):
        """Position and cash of every participant with a fill, in participant order."""
        return self._rows("qs_book_accounts", Account)

    def stats(self):
        return self._one("qs_book_summary", Stats)

    # -- the event log

    def save(self):
        """The event log in the binary format of docs/ORDER_BOOK.md."""
        lib, handle = library(), self._live()
        length = ctypes.c_size_t()
        check(lib.qs_book_save(handle, None, 0, ctypes.byref(length)))
        buffer = ctypes.create_string_buffer(length.value)
        check(lib.qs_book_save(handle, buffer, length.value, ctypes.byref(length)))
        return buffer.raw[: length.value]

    def events(self):
        return decode_log(self.save())[1]
