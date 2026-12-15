import tempfile
from pathlib import Path
import unittest
from unittest import mock
import lumye_call_tool as app


class ToolTests(unittest.TestCase):
    def test_sites(self):
        items = app.entries()
        self.assertGreaterEqual(len(items), 5)
        self.assertTrue(any(i['id'] == 'hawking' for i in items))
        self.assertTrue(all(i['url'].startswith('https://') for i in items))

    def test_html(self):
        markup = app.page()
        self.assertIn('Lumÿè Call Tool', markup)
        self.assertIn('Hawking-Strahlung', markup)
        self.assertIn('Quick Share', markup)
        self.assertIn('127.0.0.1', markup)

    def test_reject_path_traversal(self):
        for name in ('../rclone.conf', '/etc/passwd', '', '.env', r'foo\\bar'):
            with self.assertRaises(ValueError):
                app.safe_filename(name)

    def test_reject_secret_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'rclone.conf'
            file.write_text('secret')
            with self.assertRaises(ValueError):
                app.validate_file(file)

    def test_upload_invocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'demo.zip'
            file.write_bytes(b'sample data')
            with mock.patch.object(app, 'require_dropbox'), mock.patch.object(app, 'run') as runner:
                runner.return_value = mock.Mock(returncode=0)
                app.upload(str(file))
                cmd = runner.call_args.args[0]
                self.assertEqual(cmd[:2], ['rclone', 'copyto'])
                self.assertEqual(cmd[-1], '--ignore-existing')
                self.assertIn('ghostfriend:Zero_Call_Studio/Inbox/demo.zip', cmd)


if __name__ == '__main__':
    unittest.main()
