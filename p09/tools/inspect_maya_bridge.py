"""Optional read-only inspector for an already-open Maya Python session.

Does NOT import/start/reload/stop the bridge, register callbacks, use Maya GUI
commands, inspect scene contents, or read pairing credentials. Print-only.
Not executed against the user's Maya by P09.1 automation.
"""
import hashlib
import json
from pathlib import Path
import sys


def inspect():
    module = sys.modules.get('mesh_scout_maya')
    if module is None:
        return {'module_loaded': False}
    state = getattr(module, '_STATE', {})
    rec = state.get('receiver')
    server = getattr(rec, 'server', None)
    thread = getattr(rec, 'thread', None)
    path = getattr(module, '__file__', None)
    # A stored callback ID is not proof that Maya has it registered or firing.
    result = dict(module_loaded=True, module_file=path,
                  file_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None,
                  receiver_present=rec is not None,
                  socket_open=server is not None and server.fileno() >= 0,
                  http_thread_alive=bool(thread and thread.is_alive()),
                  timer_handle_present=state.get('timer') is not None,
                  timer_id=state.get('timer'),
                  status=state.get('status'),
                  busy=state.get('busy') is not None)
    if callable(getattr(module, 'diagnostics', None)):
        result['lifecycle'] = module.diagnostics()
    return result


if __name__ == '__main__':
    print(json.dumps(inspect(), ensure_ascii=False, indent=2))
