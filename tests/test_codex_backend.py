import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from agent.codex_backend import complete


class BackendTest(unittest.TestCase):
    def test_cli_json_and_history(self):
        def run(command, **kwargs):
            Path(command[command.index('--output-last-message') + 1]).write_text('{"response":"accept"}')
            self.assertIn('read-only', command)
            self.assertIn('--ignore-user-config', command)
            return SimpleNamespace(returncode=0)
        with patch.dict('os.environ', {'HYPERAGENTS_CODEX_QUEUE': ''}), patch('agent.codex_backend.subprocess.run', side_effect=run):
            response, history, info = complete('question', [{'role':'assistant','text':'prior'}])
        self.assertEqual(response, '<json>{"response": "accept"}</json>')
        self.assertEqual(len(history), 3)
        self.assertEqual(info['model'], 'gpt-6.1-sol')

    def test_cli_failure(self):
        with patch.dict('os.environ', {'HYPERAGENTS_CODEX_QUEUE': ''}), patch('agent.codex_backend.subprocess.run', return_value=SimpleNamespace(returncode=1, stderr='failed')):
            with self.assertRaisesRegex(RuntimeError, 'failed'):
                complete('question')

    def test_queue_roundtrip_and_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            def worker():
                for _ in range(100):
                    requests = list(Path(folder).glob('*.request'))
                    if requests:
                        request = requests[0]
                        self.assertEqual(json.loads(request.read_text())['msg'], 'question')
                        request.with_suffix('.response').write_text(json.dumps(dict(response='ok',history=[],info={})))
                        return
                    time.sleep(0.02)
            thread = threading.Thread(target=worker)
            thread.start()
            with patch.dict('os.environ', {'HYPERAGENTS_CODEX_QUEUE': folder}):
                self.assertEqual(complete('question')[0], 'ok')
            thread.join()
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
