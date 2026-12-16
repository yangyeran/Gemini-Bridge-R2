"""Local paging and byte-continuation regressions; no network or installed host."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gemini_bridge import project_edit as edit
from gemini_bridge.files import add_file_tools
from gemini_bridge.permission_engine import ProtectedMCP


class ReadPageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "fixture.txt"

    def test_exact_text_hash_and_end(self):
        for text in ("", "a", "\n", "\r\n\n", "汉字\r\n👋\rX\u2028\nend", "\n" * 65536 + "end"):
            data = text.encode()
            self.path.write_bytes(data)
            total = text.count("\n") + int(bool(text) and not text.endswith("\n"))
            for start in {1, max(1, total), total + 1}:
                page = edit.lines_at(self.path, start, 2)
                self.assertEqual(page["total_lines"], total)
                self.assertEqual(page["sha256"], hashlib.sha256(data).hexdigest())
                lines = text.split("\n")
                expected = [line + "\n" for line in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
                self.assertEqual(page["text"], "".join(expected[start-1:start+1]))
                self.assertEqual(page["next_line"], start + 2 if start + 2 <= total else None)
            with self.assertRaises(ValueError):
                edit.lines_at(self.path, total + 2, 1)

    def test_response_limit_and_binary(self):
        self.path.write_bytes(("👋" * (edit.RESPONSE_LIMIT - 1) + "\nmore").encode())
        self.assertEqual(edit.lines_at(self.path, 1, 2)["next_line"], 2)
        self.path.write_bytes(b"a\n" + b"x" * (edit.RESPONSE_LIMIT + 1))
        self.assertEqual(edit.lines_at(self.path, 1, 3)["text"], "a\n")
        with self.assertRaisesRegex(ValueError, "offset=2"):
            edit.lines_at(self.path, 2, 1)
        for invalid in (b"x\n\x00", b"x\n\xff"):
            self.path.write_bytes(invalid)
            with self.assertRaises(ValueError):
                edit.lines_at(self.path, 1, 1)

    def test_large_preview_does_not_grant_edit_hash(self):
        with self.path.open("wb") as f:
            for _ in range(129):
                f.write(b"abcd" * 16384)
        with self.assertRaisesRegex(ValueError, "scan limit"):
            edit.lines_at(self.path, 2, 1)
        with self.assertRaises(ValueError):
            edit.read_text(self.path)
        with self.path.open("r+b") as f:
            f.write("首行\r\n次行\n".encode())
        page = edit.lines_at(self.path, 2, 2)
        self.assertEqual(page["text"], "次行\n")
        self.assertTrue(page["read_only_preview"])
        self.assertFalse(page["partial_line"])
        self.assertIsNone(page["sha256"])
        self.assertIsNone(page["total_lines"])
        self.assertEqual(page["next_line"], 3)
        self.assertEqual(page["next_offset"], len("首行\r\n次行\n".encode()))

    async def test_minified_utf8_continuation_via_tool(self):
        with self.path.open("wb") as f:
            for _ in range(130):
                f.write("文".encode() * 22000)
        first = edit.lines_at(self.path, 1, 100)
        self.assertTrue(first["partial_line"])
        self.assertIsNone(first["next_line"])
        self.assertEqual(first["next_offset"], 16383)
        mcp = ProtectedMCP("Read byte range")
        # Use a synthetic home, just like test_call_summary on Windows.
        with patch.object(Path, "home", return_value=self.root / "home"), patch.dict(
            "os.environ", {"LOCALAPPDATA": str(self.root / "local"), "APPDATA": str(self.root / "roaming")}
        ):
            add_file_tools(mcp, self.root, self.root / "private")
            second = await mcp._tool_manager.get_tool("read_file").run(
                {"path": first["path"], "offset": first["next_offset"], "max_bytes": 8}
            )
        self.assertEqual(second["content"], "文文")
        self.assertEqual(second["file_bytes"], first["file_bytes"])
        self.assertEqual(second["bytes_read"], 6)
        self.assertEqual(second["next_offset"], 16389)
        self.assertEqual(first["text"] + second["content"], "文" * 5463)
