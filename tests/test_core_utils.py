"""Tests for core/utils.py — validate_api_key, file_digest, files_cache_key.

Pure Python functions; no stubs needed.
"""

import hashlib
import io
import unittest

from core.utils import file_digest, files_cache_key, validate_api_key


class FakeFile:
    def __init__(self, name: str, content: bytes):
        self.name = name
        self._data = content
        self._pos = 0

    def read(self, n=-1):
        data = self._data[self._pos:] if n == -1 else self._data[self._pos:self._pos + n]
        self._pos += len(data)
        return data

    def seek(self, pos):
        self._pos = pos


class TestValidateApiKey(unittest.TestCase):
    def test_valid_key_returned(self):
        self.assertEqual(validate_api_key("sk-abc"), "sk-abc")

    def test_whitespace_stripped(self):
        self.assertEqual(validate_api_key("  sk-abc  "), "sk-abc")

    def test_none_raises(self):
        with self.assertRaises(ValueError):
            validate_api_key(None)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            validate_api_key("")

    def test_whitespace_only_raises(self):
        with self.assertRaises(ValueError):
            validate_api_key("   ")

    def test_custom_name_in_error(self):
        with self.assertRaises(ValueError) as ctx:
            validate_api_key(None, "TAVILY_API_KEY")
        self.assertIn("TAVILY_API_KEY", str(ctx.exception))


class TestFileDigest(unittest.TestCase):
    def test_same_content_same_digest(self):
        f1 = FakeFile("a.pdf", b"content")
        f2 = FakeFile("b.pdf", b"content")
        self.assertEqual(file_digest(f1), file_digest(f2))

    def test_different_content_different_digest(self):
        f1 = FakeFile("a.pdf", b"hello")
        f2 = FakeFile("a.pdf", b"world")
        self.assertNotEqual(file_digest(f1), file_digest(f2))

    def test_seek_reset_after_digest(self):
        f = FakeFile("a.pdf", b"data")
        file_digest(f)
        self.assertEqual(f.read(), b"data")

    def test_digest_matches_sha256(self):
        content = b"test"
        f = FakeFile("a.pdf", content)
        self.assertEqual(file_digest(f), hashlib.sha256(content).hexdigest())

    def test_works_with_bytesio(self):
        buf = io.BytesIO(b"bytes io content")
        buf.name = "test.pdf"
        result = file_digest(buf)
        self.assertEqual(result, hashlib.sha256(b"bytes io content").hexdigest())


class TestFilesCacheKey(unittest.TestCase):
    def test_key_contains_filename(self):
        f = FakeFile("notes.pdf", b"abc")
        self.assertIn("notes.pdf", files_cache_key([f]))

    def test_key_changes_with_content(self):
        f1 = FakeFile("notes.pdf", b"v1")
        f2 = FakeFile("notes.pdf", b"v2")
        self.assertNotEqual(files_cache_key([f1]), files_cache_key([f2]))

    def test_key_changes_with_filename(self):
        f1 = FakeFile("a.pdf", b"same")
        f2 = FakeFile("b.pdf", b"same")
        self.assertNotEqual(files_cache_key([f1]), files_cache_key([f2]))

    def test_multiple_files_separated(self):
        f1 = FakeFile("a.pdf", b"aaa")
        f2 = FakeFile("b.pdf", b"bbb")
        key = files_cache_key([f1, f2])
        self.assertIn("a.pdf", key)
        self.assertIn("b.pdf", key)
        self.assertIn("|", key)

    def test_order_matters(self):
        f1 = FakeFile("a.pdf", b"aaa")
        f2 = FakeFile("b.pdf", b"bbb")
        self.assertNotEqual(files_cache_key([f1, f2]), files_cache_key([f2, f1]))


if __name__ == "__main__":
    unittest.main()
