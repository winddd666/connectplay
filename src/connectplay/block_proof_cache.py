"""Bounded process-local memoization of exact, independently replayed proof payloads.

Keys contain the full typed payload, not its hash. Only successful verifier
returns are cached. Containers must stay unchanged during a synchronous replay.
The byte budget bounds resident key storage plus a conservative per-entry charge;
large or unsupported payloads go straight to the verifier without being cached.
"""

import struct
from collections import OrderedDict
from threading import Lock


class _Uncacheable(Exception):
    pass


def _encode(value, buffer, maximum):
    kind = type(value)
    if kind is type(None):
        buffer.extend(b"N")
    elif kind is bool:
        buffer.extend(b"B1" if value else b"B0")
    elif kind is int:
        buffer.extend(b"I" + str(value).encode("ascii") + b";")
    elif kind is float:
        buffer.extend(b"F" + struct.pack("!d", value))
    elif kind in (str, bytes):
        encoded = value.encode("utf-8") if kind is str else value
        buffer.extend((b"S" if kind is str else b"Y") + str(len(encoded)).encode() + b":")
        buffer.extend(encoded)
    elif kind in (list, tuple):
        buffer.extend((b"L" if kind is list else b"T") + str(len(value)).encode() + b"[")
        for item in value:
            _encode(item, buffer, maximum)
        buffer.extend(b"]")
    elif kind is dict:
        items = []
        for key, item in value.items():
            key_buffer = bytearray()
            _encode(key, key_buffer, maximum)
            items.append((bytes(key_buffer), item))
        buffer.extend(b"D" + str(len(items)).encode() + b"{")
        for key, item in sorted(items, key=lambda pair: pair[0]):
            buffer.extend(key)
            _encode(item, buffer, maximum)
        buffer.extend(b"}")
    else:
        raise _Uncacheable
    if len(buffer) > maximum:
        raise _Uncacheable


class ProofReplayCache:
    def __init__(self, *, max_entries=4096, max_bytes=128 * 1024 * 1024):
        if type(max_entries) is not int or max_entries < 0 or type(max_bytes) is not int:
            raise ValueError("invalid proof cache bounds")
        if max_bytes < 0:
            raise ValueError("invalid proof cache bounds")
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._entries = OrderedDict()
        self._bytes = 0
        self._lock = Lock()
        self.hits = self.misses = self.bypasses = self.evictions = 0

    @property
    def stats(self):
        with self._lock:
            return {"hits": self.hits, "misses": self.misses, "bypasses": self.bypasses,
                    "evictions": self.evictions, "entries": len(self._entries),
                    "charged_bytes": self._bytes, "max_bytes": self.max_bytes,
                    "max_entries": self.max_entries}

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._bytes = 0
            self.hits = self.misses = self.bypasses = self.evictions = 0

    def replay(self, size, targets, certificate, defender, verifier):
        # Include scalar/container types: 4 versus 4.0, True versus 1, and a
        # certificate's list versus tuple must not bypass its format checks.
        buffer = bytearray()
        try:
            if not self.max_entries or self.max_bytes <= 512:
                raise _Uncacheable
            _encode((size, targets, certificate, defender), buffer, self.max_bytes - 512)
            # Different checker functions never share a result, even when they
            # are passed equal proof data during a test or a runtime replacement.
            key = verifier, bytes(buffer)
            hash(verifier)
        except (_Uncacheable, RecursionError, UnicodeError, TypeError):
            with self._lock:
                self.bypasses += 1
            return verifier(size, targets, certificate, defender)
        with self._lock:
            if key in self._entries:
                count = self._entries[key]
                self._entries.move_to_end(key)
                self.hits += 1
                return count
            self.misses += 1
        count = verifier(size, targets, certificate, defender)
        if type(count) is not int or count < 0:
            return count
        charge = len(key[1]) + 512
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                return count
            while self._entries and (len(self._entries) >= self.max_entries
                                     or self._bytes + charge > self.max_bytes):
                old_key, _ = self._entries.popitem(last=False)
                self._bytes -= len(old_key[1]) + 512
                self.evictions += 1
            self._entries[key] = count
            self._bytes += charge
        return count


LOCAL_PROOF_CACHE = ProofReplayCache()


def cached_replay(size, targets, certificate, defender, verifier):
    return LOCAL_PROOF_CACHE.replay(size, targets, certificate, defender, verifier)
