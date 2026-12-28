UINT_VAR_MAX = 0x3FFFFFFFFFFFFFFF
UINT_VAR_MAX_SIZE = 8


class BufferReadError(ValueError):
    """Raised when a read extends beyond the available data."""


class BufferWriteError(ValueError):
    """Raised when a write extends beyond the buffer capacity."""


class Buffer:
    """A fixed-capacity buffer for writing or a bytes-backed buffer for reading."""

    __slots__ = ("_data", "_capacity", "_pos")

    def __init__(self, *, capacity: int | None = None, data: bytes | None = None):
        if (capacity is None) == (data is None):
            raise TypeError("Specify exactly one of capacity or data")
        if capacity is not None:
            if capacity < 0:
                raise ValueError("Capacity cannot be negative")
            self._data = bytearray(capacity)
            self._capacity = capacity
        else:
            self._data = bytearray(data or b"")
            self._capacity = len(self._data)
        self._pos = 0

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def data(self) -> bytes:
        return bytes(self._data[: self._pos])

    def eof(self) -> bool:
        return self._pos == self._capacity

    def tell(self) -> int:
        return self._pos

    def seek(self, pos: int) -> None:
        if not 0 <= pos <= self._capacity:
            raise BufferReadError("Seek out of bounds")
        self._pos = pos

    def data_slice(self, start: int, end: int) -> bytes:
        if start < 0 or end > self._capacity or end < start:
            raise BufferReadError("Read out of bounds")
        return bytes(self._data[start:end])

    def _read(self, length: int) -> bytes:
        end = self._pos + length
        if length < 0 or end > self._capacity:
            raise BufferReadError("Read out of bounds")
        result = bytes(self._data[self._pos : end])
        self._pos = end
        return result

    def pull_bytes(self, length: int) -> bytes:
        return self._read(length)

    def pull_uint8(self) -> int:
        return self._read(1)[0]

    def _write(self, data: bytes) -> None:
        end = self._pos + len(data)
        if end > self._capacity:
            raise BufferWriteError("Write out of bounds")
        self._data[self._pos : end] = data
        self._pos = end

    def push_bytes(self, data: bytes) -> None:
        self._write(data)

    def push_uint8(self, value: int) -> None:
        self._write(bytes((value,)))

    def push_uint16(self, value: int) -> None:
        self._write(value.to_bytes(2, "big"))

    def push_uint32(self, value: int) -> None:
        self._write(value.to_bytes(4, "big"))

    def push_uint64(self, value: int) -> None:
        self._write(value.to_bytes(8, "big"))

    def pull_uint16(self) -> int:
        return int.from_bytes(self._read(2), "big")

    def pull_uint32(self) -> int:
        return int.from_bytes(self._read(4), "big")

    def pull_uint64(self) -> int:
        return int.from_bytes(self._read(8), "big")

    def push_uint_var(self, value: int) -> None:
        self._write(encode_uint_var(value))

    def pull_uint_var(self) -> int:
        if self._pos >= self._capacity:
            raise BufferReadError("Read out of bounds")
        first = self._data[self._pos]
        length = 1 << (first >> 6)
        value = int.from_bytes(self._read(length), "big")
        return value & (UINT_VAR_MAX >> (8 * (8 - length)))


def encode_uint_var(value: int) -> bytes:
    """Encode a QUIC variable-length integer."""
    if not 0 <= value <= UINT_VAR_MAX:
        raise ValueError("Integer is out of range")
    if value <= 0x3F:
        return value.to_bytes(1, "big")
    if value <= 0x3FFF:
        return (value | 0x4000).to_bytes(2, "big")
    if value <= 0x3FFFFFFF:
        return (value | 0x80000000).to_bytes(4, "big")
    return (value | 0xC000000000000000).to_bytes(8, "big")


def size_uint_var(value: int) -> int:
    """Return the encoded size of a QUIC variable-length integer."""
    if not 0 <= value <= UINT_VAR_MAX:
        raise ValueError("Integer is out of range")
    if value <= 0x3F:
        return 1
    if value <= 0x3FFF:
        return 2
    if value <= 0x3FFFFFFF:
        return 4
    return 8
