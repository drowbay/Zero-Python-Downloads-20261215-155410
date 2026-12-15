import contextlib
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bridge import Bridge, BridgeError, valid_filename, main


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.conf = {
            "allowed_hosts": ["example.org", "www.example.org"],
            "max_file_bytes": 20,
            "use_tor": False,
            "cloud_folder": "LumiBridge",
            "cloud_remotes": {"dropbox": "lumi_dropbox", "google": "lumi_google", "microsoft": "lumi_onedrive"}
        }
        self.bridge = Bridge(self.root, self.conf)

    def tearDown(self):
        self.temp.cleanup()

    def test_reject_path_traversal(self):
        for value in ("../secret", "a/secret", "a\\b", "..", ".hidden", "hello world", "a..b"):
            with self.subTest(value=value), self.assertRaises(BridgeError):
                valid_filename(value)

    def test_valid_filename(self):
        self.assertEqual(valid_filename("test-123.json"), "test-123.json")

    def test_reject_symlink(self):
        other = self.root / "secret.txt"
        other.write_text("SECRET")
        (self.bridge.locker / "alias.txt").symlink_to(other)
        with self.assertRaises(BridgeError):
            self.bridge.path("alias.txt", must_exist=True)

    def test_reject_symlink_locker(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            (p / "locker").symlink_to(self.bridge.locker)
            with self.assertRaises(BridgeError):
                Bridge(p, self.conf)

    def test_reject_http_redirect_to_local(self):
        with self.assertRaises(BridgeError):
            self.bridge.check_url("http://example.org/file")
        with self.assertRaises(BridgeError):
            self.bridge.check_url("https://127.0.0.1/file")
        with self.assertRaises(BridgeError):
            self.bridge.check_url("https://evil.example/file")
        with self.assertRaises(BridgeError):
            self.bridge.check_url("https://example.org:8080/file")
        with self.assertRaises(BridgeError):
            self.bridge.check_url("https://admin:pass@example.org/")

    @patch("socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("192.168.0.1", 443))])
    def test_reject_private_dns(self, _):
        with self.assertRaisesRegex(BridgeError, "nichtöffentliche"):
            self.bridge.check_url("https://example.org/")

    def test_tor_url_skips_local_dns(self):
        self.conf["use_tor"] = True
        with patch("socket.getaddrinfo", side_effect=AssertionError("must not resolve locally")):
            self.assertEqual(self.bridge.check_url("https://example.org/"), "example.org")

    def test_max_size(self):
        (self.bridge.locker / "large.txt").write_text("this file is definitely too big")
        with self.assertRaises(BridgeError):
            self.bridge.path("large.txt", must_exist=True)

    def test_valid_cloud_mapping(self):
        with patch.object(self.bridge, "rclone", side_effect=["lumi_dropbox:\nlumi_google:\nlumi_onedrive:", "[lumi_google]\ntype = drive\ntoken = SENSITIVE"]):
            self.assertEqual(self.bridge.cloud_path("google", "report.json"), "lumi_google:LumiBridge/report.json")

    def test_wrong_backend_rejected(self):
        with patch.object(self.bridge, "rclone", side_effect=["lumi_google:", "[lumi_google]\ntype = local"]):
            with self.assertRaisesRegex(BridgeError, "erwarteten Typ"):
                self.bridge.cloud_path("google", "report.json")

    def test_upload_no_overwrite_by_default(self):
        (self.bridge.locker / "report.json").write_text("{}")
        with patch.object(self.bridge, "rclone", side_effect=["lumi_dropbox:", "[lumi_dropbox]\ntype = dropbox", ""]) as r:
            with contextlib.redirect_stdout(io.StringIO()):
                self.bridge.upload("report.json", provider="dropbox")
        self.assertIn("--ignore-existing", r.call_args_list[-1].args)
        self.assertIn('"provider": "dropbox"', (self.root / "audit.jsonl").read_text())

    def test_cloud_download_atomic(self):
        def fake_rclone(*a, **_kw):
            if a[0] == "listremotes":
                return "lumi_onedrive:"
            if a[:2] == ("config", "show"):
                return "[lumi_onedrive]\ntype = onedrive"
            if a[0] == "copyto":
                Path(a[2]).write_text("SAFE")
            return ""
        with patch.object(self.bridge, "rclone", side_effect=fake_rclone):
            with contextlib.redirect_stdout(io.StringIO()):
                self.bridge.cloud_download("sample.txt", provider="microsoft")
        self.assertEqual((self.bridge.locker / "sample.txt").read_text(), "SAFE")

    def test_duplicate_local_target_not_overwritten(self):
        (self.bridge.locker / "exists.txt").write_text("old")
        with self.assertRaisesRegex(BridgeError, "existiert"):
            self.bridge.cloud_download("exists.txt", provider="microsoft")
        self.assertEqual((self.bridge.locker / "exists.txt").read_text(), "old")

    def test_cli_doctor(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["doctor"], bridge=self.bridge), 0)
        self.assertIn("Lumi Link Bridge", out.getvalue())


if __name__ == "__main__":
    unittest.main()
