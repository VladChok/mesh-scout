"""One explicit operator-local entry for a separately authorized isolated Maya host."""
import os
from pathlib import Path

from adapter import Companion, attach, digest, local, read_file, require, strict_json
from runner import PinnedForge
from .controller import Controller

_context = None


def receiver_live(receiver):
    return bool(getattr(receiver, 'thread', None) and receiver.thread.is_alive()
                and getattr(receiver, 'server', None) and receiver.server.socket.fileno() >= 0)


def register_context(companion, *, service=None, live=None, allow_isolated=False):
    """In-process registration only. Does not discover/observe a receiver or disk job."""
    global _context
    require(allow_isolated is True and type(companion) is Companion, 'HOLD_ISOLATED_UI_REQUIRED')
    require(_context is None, 'HOLD_UI_ALREADY_CONFIGURED')
    check = live or (lambda: receiver_live(companion.ledger.receiver))
    controller = Controller(companion, receiver_live=check)
    _context = dict(controller=controller, service=service)
    return controller


def show():
    require(_context is not None, 'HOLD_UI_NOT_CONFIGURED')
    from .maya_panel import show as show_panel
    return show_panel(_context['controller'])


def add_session_button():
    require(_context is not None, 'HOLD_UI_NOT_CONFIGURED')
    from .maya_panel import add_session_entry
    return add_session_entry(show)


def shutdown():
    """Refuse active or pending UI work; never silently cancel native diagnostics."""
    global _context
    if _context is None:
        return
    controller = _context['controller']
    with controller.lock:
        require(not controller.working and controller.companion.active is None, 'HOLD_UI_BUSY')
        if _context['service']:
            _context['service'].close()
        controller.close()
        from .maya_panel import close_all
        close_all()
        _context = None


def launch_isolated(receiver, config, config_sha256, *, allow_isolated=False):
    """Explicit config+profile guard; no production fallback or persisted shelf entry.

    Caller supplies the existing authenticated isolated receiver *before* new
    imports. The fresh observer ledger cannot adopt preexisting jobs.
    """
    require(allow_isolated is True and _context is None, 'HOLD_ISOLATED_UI_REQUIRED')
    raw = read_file(local(config), 32768)
    require(digest(raw) == config_sha256, 'HOLD_UI_CONFIG_PIN')
    cfg = strict_json(raw)
    fields = {'schema','qa_root','marker_sha256','release_root','forge_config','forge_config_sha256','python','python_sha256'}
    require(isinstance(cfg, dict) and set(cfg) == fields and cfg['schema'] == 'mesh-scout-p04-ui-host/v1', 'HOLD_UI_CONFIG')
    root = local(cfg['qa_root'])
    marker_raw = read_file(root/'P04_ISOLATED_QA.json', 4096)
    require(digest(marker_raw) == cfg['marker_sha256'], 'HOLD_UI_PROFILE')
    marker = strict_json(marker_raw)
    require(marker == {'purpose':'P04_ISOLATED_QA','primary':False,'profile':str(root/'profile')}
            and local(os.environ.get('MAYA_APP_DIR', '')) == root/'profile'
            and local(receiver.import_root) == root/'originals'
            and receiver_live(receiver), 'HOLD_UI_PROFILE')
    # Lazy GUI capability check. No initialize(), scene load or receiver start here.
    import maya.cmds as cmds
    require(not cmds.about(batch=True), 'HOLD_UI_REQUIRES_GUI')
    runner = PinnedForge(release_root=cfg['release_root'], import_root=receiver.import_root,
                         config=cfg['forge_config'], config_sha256=cfg['forge_config_sha256'],
                         python=cfg['python'], python_sha256=cfg['python_sha256'], qa_output=root/'forge')
    # Direct trusted Companion is used by Maya; same existing authenticated routes,
    # ephemeral loopback port, no pairing/ACL/registry mutation or browser client.
    service = attach(receiver, runner, port=0)
    try:
        controller = register_context(service.companion, service=service, allow_isolated=True)
        panel = show()
        add_session_button()
        return controller, panel
    except BaseException:
        # No inspect is automatically dispatched by bootstrap. A failed widget
        # creation may overlap a read-only refresh; roll back service/UI without
        # waiting on the GUI thread or adopting/dispatching any job.
        service.close()
        if _context is not None:
            with _context['controller'].lock:
                _context['controller'].closed = True
            from .maya_panel import close_all
            close_all()
            globals()['_context'] = None
        raise
