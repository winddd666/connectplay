"""Read one complete JSON proof at a time and bind its semantic identity.

This module does not establish game safety. An admission needs an unchanged
original pool plus its previously completed, matching full verification.
The scanner supports ASCII JSON pools and exact uncompressed byte checkpoints.
"""

import json

from connectplay.label_transport import target_family


def match_certificate_identity(identity, pool_sha256, pool_index, targets):
    """Check scalar identity against a scanned member of an exact complete pool."""
    semantic = identity.get("certificate_semantic_sha256")
    if (
        identity.get("ordinary_full_pool_sha256") != pool_sha256
        or identity.get("pool_index") != pool_index
        or identity.get("size") != 24
        or list(target_family(24, targets)) != identity.get("targets")
        or list(target_family(24, identity.get("original_targets"))) != identity["targets"]
        or not isinstance(semantic, str)
        or len(semantic) != 64
        or any(c not in "0123456789abcdef" for c in semantic)
        or type(identity.get("checked_states")) is not int
        or identity["checked_states"] < 0
    ):
        raise ValueError("scalar policy differs from the complete original pool member")


def match_completed_replay(identity, report):
    """Match a retained complete certificate to its representative replay report.

    File hashes and original whole-pool provenance are separately mandatory;
    this scalar check alone never establishes the proof's game truth.
    """
    if (
        report.get("verified") is not True
        or report.get("status") != "independently_replayed_safe"
        or list(target_family(24, report.get("targets"))) != identity["targets"]
        or type(report.get("checked_states")) is not int
        or report["checked_states"] != identity["checked_states"]
    ):
        raise ValueError("source has no matching completed full safe-proof replay")


class JsonStream:
    def __init__(self, stream, *, offset=0, chunk_size=8 << 20):
        if type(chunk_size) is not int or chunk_size < 1:
            raise ValueError("invalid read chunk")
        self.stream = stream
        self.buffer = ""
        self.cursor = 0
        self.base = offset
        self.chunk_size = chunk_size
        self.eof = False
        self.decoder = json.JSONDecoder(parse_constant=self.bad_constant)

    @staticmethod
    def bad_constant(value):
        raise ValueError("non-JSON numeric constant: " + value)

    @property
    def position(self):
        return self.base + self.cursor

    def fill(self):
        self.base += self.cursor
        self.buffer = self.buffer[self.cursor :]
        self.cursor = 0
        chunk = self.stream.read(self.chunk_size)
        if not isinstance(chunk, str) or not chunk.isascii():
            raise ValueError("byte checkpoints require ASCII JSON")
        self.buffer += chunk
        if not chunk:
            self.eof = True

    def peek(self):
        while True:
            while self.cursor < len(self.buffer) and self.buffer[self.cursor] in " \t\r\n":
                self.cursor += 1
            if self.cursor < len(self.buffer):
                return self.buffer[self.cursor]
            if self.eof:
                return ""
            self.fill()

    def expect(self, token):
        if self.peek() != token:
            raise ValueError("invalid JSON delimiter: expected " + token)
        self.cursor += 1

    def value(self):
        if not self.peek():
            raise ValueError("truncated JSON value")
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer, self.cursor)
            except json.JSONDecodeError:
                if self.eof:
                    raise
                self.fill()
                continue
            # A token may end exactly at a read boundary, especially numbers.
            if end == len(self.buffer) and not self.eof:
                self.fill()
                continue
            if end < len(self.buffer) and self.buffer[end] not in " \t\r\n,:]}":
                raise ValueError("JSON value has an invalid suffix")
            self.cursor = end
            return value

    def object_array(self, key="certificates", *, resume_count=None, metadata=None):
        """Yield (index, complete item, next byte offset), then finish metadata.

        `resume_count` requires a trusted earlier checkpoint directly after the
        last yielded item and its prefix metadata. Exhaust this iterator to
        validate the closing object and exact EOF. Metadata is updated in place.
        """
        metadata = {} if metadata is None else metadata
        seen = set(metadata)
        count = 0 if resume_count is None else resume_count
        found = resume_count is not None
        if resume_count is not None:
            seen.add(key)
            yield from self._array_items(count, continuation=True)
        else:
            self.expect("{")
            if self.peek() == "}":
                raise ValueError("missing proof array")
            while True:
                name = self.value()
                if not isinstance(name, str) or name in seen:
                    raise ValueError("duplicate or non-string pool field")
                seen.add(name)
                self.expect(":")
                if name == key:
                    found = True
                    self.expect("[")
                    yield from self._array_items(0, continuation=False)
                    break
                metadata[name] = self.value()
                if self.peek() == "}":
                    break
                self.expect(",")
        if not found:
            raise ValueError("missing proof array")
        while self.peek() == ",":
            self.expect(",")
            name = self.value()
            if not isinstance(name, str) or name in seen:
                raise ValueError("duplicate or non-string pool field")
            seen.add(name)
            self.expect(":")
            metadata[name] = self.value()
        self.expect("}")
        if self.peek():
            raise ValueError("trailing data after proof pool")

    def _array_items(self, count, *, continuation):
        if continuation:
            if self.peek() != "]":
                self.expect(",")
                if self.peek() == "]":
                    raise ValueError("trailing comma in resumed proof array")
        elif self.peek() == "]":
            self.expect("]")
            return
        while self.peek() != "]":
            value = self.value()
            yield count, value, self.position
            count += 1
            if self.peek() == "]":
                break
            self.expect(",")
            if self.peek() == "]":
                raise ValueError("trailing comma in proof array")
        self.expect("]")


def containment_frontier(signatures):
    """Return maximal true-line sets and an explicit retained witness per input.

    Coordinates must already refer to the same fixed physical occurrence.
    Integer bits index distinct *unfolded* actual lines. This operation never
    compares raw counts alone and does not claim validity on another geometry.
    """
    if any(type(value) is not int or value < 0 for value in signatures):
        raise ValueError("invalid physical line set")
    unique = {}
    for i, signature in enumerate(signatures):
        unique.setdefault(signature, i)
    ordered = sorted(unique, key=lambda value: (-value.bit_count(), unique[value]))
    retained, witnesses = [], {}
    for signature in ordered:
        containing = next((other for other in retained if signature & other == signature), None)
        if containing is None:
            retained.append(signature)
        else:
            witnesses[signature] = containing
    kept = [unique[signature] for signature in retained]
    rows = []
    for i, signature in enumerate(signatures):
        if i in kept:
            continue
        stronger = witnesses.get(signature, signature)
        rows.append(
            {
                "removed_policy_index": i,
                "retained_policy_index": unique[stronger],
                "reason": "identical_true_line_set"
                if signature == stronger
                else "strict_true_line_containment",
                "removed_line_signature": hex(signature),
                "retained_line_signature": hex(stronger),
                "additional_true_line_signature": hex(stronger ^ signature),
                "unmatched_removed_lines": [],
            }
        )
    return kept, rows
