import subprocess
import unittest
from unittest.mock import patch

from gemini_bridge.native_host import dispatch
from gemini_bridge.private_release import latest


class PrivateRelease(unittest.TestCase):
    @patch("gemini_bridge.private_release.shutil.which", return_value="gh")
    @patch("gemini_bridge.private_release.subprocess.run")
    def test_private_only(self, run, which):
        msg = {"v": 1, "op": "update.private"}
        self.assertFalse(dispatch(dict(msg, repo="untrusted"))["ok"])
        run.assert_not_called()
        run.return_value.stdout = b'{"tag_name":"v0.3.0","body":"private","html_url":"untrusted"}'
        self.assertEqual(dispatch(msg)["data"], {"tag_name": "v0.3.0", "published_at": ""})
        self.assertIn("repos/yangyeran/Gemini-Bridge-R2/releases/latest", run.call_args.args[0])
        run.return_value.stdout = b'{"tag_name":"../a"}'
        self.assertRaises(RuntimeError, latest)
        run.side_effect = subprocess.TimeoutExpired("gh", 7)
        self.assertFalse(dispatch(msg)["ok"])
