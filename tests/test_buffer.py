import unittest

from rivencore.buffer import (
    UINT_VAR_MAX,
    Buffer,
    BufferReadError,
    BufferWriteError,
    encode_uint_var,
    size_uint_var,
)


class BufferTest(unittest.TestCase):
    def test_data_slice_and_seek(self) -> None:
        buf = Buffer(data=b"abcdef")
        self.assertEqual(buf.capacity, 6)
        self.assertEqual(buf.data_slice(1, 4), b"bcd")
        buf.seek(2)
        self.assertEqual(buf.pull_bytes(2), b"cd")
        self.assertEqual(buf.tell(), 4)
        with self.assertRaises(BufferReadError):
            buf.data_slice(4, 3)

    def test_eof_and_read_bounds(self) -> None:
        buf = Buffer(data=b"x")
        self.assertFalse(buf.eof())
        self.assertEqual(buf.pull_uint8(), ord("x"))
        self.assertTrue(buf.eof())
        with self.assertRaises(BufferReadError):
            buf.pull_uint8()
        with self.assertRaises(BufferReadError):
            buf.seek(2)

    def test_fixed_width_values(self) -> None:
        writer = Buffer(capacity=15)
        writer.push_uint8(0x12)
        writer.push_uint16(0x3456)
        writer.push_uint32(0x789ABCDE)
        writer.push_uint64(0x0123456789ABCDEF)
        self.assertEqual(
            writer.data, bytes.fromhex("12 3456 789abcde 0123456789abcdef")
        )

        reader = Buffer(data=writer.data)
        self.assertEqual(reader.pull_uint8(), 0x12)
        self.assertEqual(reader.pull_uint16(), 0x3456)
        self.assertEqual(reader.pull_uint32(), 0x789ABCDE)
        self.assertEqual(reader.pull_uint64(), 0x0123456789ABCDEF)
        self.assertTrue(reader.eof())

    def test_push_bytes_and_uint_var(self) -> None:
        values = (0, 63, 64, 16383, 16384, 2**30, UINT_VAR_MAX)
        capacity = 1 + sum(size_uint_var(value) for value in values)
        writer = Buffer(capacity=capacity)
        writer.push_bytes(b"x")
        for value in values:
            writer.push_uint_var(value)
        self.assertEqual(writer.tell(), capacity)
        self.assertTrue(writer.eof())

        reader = Buffer(data=writer.data)
        self.assertEqual(reader.pull_bytes(1), b"x")
        self.assertEqual(tuple(reader.pull_uint_var() for _ in values), values)
        self.assertTrue(reader.eof())

    def test_read_and_write_bounds_do_not_advance_cursor(self) -> None:
        reader = Buffer(data=b"ab")
        with self.assertRaises(BufferReadError):
            reader.pull_bytes(3)
        self.assertEqual(reader.tell(), 0)

        writer = Buffer(capacity=2)
        with self.assertRaises(BufferWriteError):
            writer.push_bytes(b"abc")
        self.assertEqual(writer.tell(), 0)
        self.assertEqual(writer.data, b"")

    def test_uint_var_encodings(self) -> None:
        vectors = (
            (0, b"\x00"),
            (63, b"\x3f"),
            (64, b"\x40\x40"),
            (16383, b"\x7f\xff"),
            (16384, b"\x80\x00\x40\x00"),
            (2**30, b"\xc0\x00\x00\x00\x40\x00\x00\x00"),
            (UINT_VAR_MAX, b"\xff\xff\xff\xff\xff\xff\xff\xff"),
        )
        for value, encoded in vectors:
            with self.subTest(value=value):
                self.assertEqual(encode_uint_var(value), encoded)
                self.assertEqual(size_uint_var(value), len(encoded))
                reader = Buffer(data=encoded)
                self.assertEqual(reader.pull_uint_var(), value)
                self.assertTrue(reader.eof())

    def test_uint_var_range_and_truncation(self) -> None:
        for value in (-1, UINT_VAR_MAX + 1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    encode_uint_var(value)
                with self.assertRaises(ValueError):
                    size_uint_var(value)
        with self.assertRaises(BufferReadError):
            Buffer(data=b"\x40").pull_uint_var()

    def test_write_bounds(self) -> None:
        buf = Buffer(capacity=1)
        buf.push_uint8(1)
        with self.assertRaises(BufferWriteError):
            buf.push_uint8(2)

    def test_constructor_requires_one_mode(self) -> None:
        with self.assertRaises(TypeError):
            Buffer()
        with self.assertRaises(TypeError):
            Buffer(capacity=1, data=b"x")

    def test_negative_capacity_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Capacity cannot be negative"):
            Buffer(capacity=-1)


if __name__ == "__main__":
    unittest.main()
