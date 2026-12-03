"""Local file queue connecting the experiment container to host Codex login."""
import json
import os
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
from agent.codex_backend import complete
load_dotenv()
QUEUE = Path('outputs/codex_queue').resolve()
QUEUE.mkdir(parents=True, exist_ok=True, mode=0o700)
print('Codex file queue ready', flush=True)
while True:
    for request in sorted(QUEUE.glob('*.request')):
        target = request.with_suffix('.response')
        if target.exists():
            continue
        try:
            body = json.loads(request.read_text())
            response, history, info = complete(body['msg'], body.get('msg_history'))
            payload = dict(response=response, history=history, info=info)
        except Exception as error:
            payload = {'error': str(error)}
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(payload))
        temporary.replace(target)
        request.unlink(missing_ok=True)
        print(f'Completed {request.stem}', flush=True)
    time.sleep(0.2)
