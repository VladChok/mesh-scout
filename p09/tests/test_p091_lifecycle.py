"""Real isolated HTTP sockets + a test double for Maya callback registration.

No Maya process, GUI, scene command, Blender process or user configuration is used.
These tests do not establish real MTimerMessage/idle-loop or GUI E2E PASS.
"""
import http.client
import importlib
import json
from pathlib import Path
import queue
import socket
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

MAYA = Path(__file__).resolve().parents[1] / 'payload/maya'
sys.path.insert(0, str(MAYA))
import mesh_scout_maya as bridge
from mesh_scout_receiver import Receiver


class Timers:
    def __init__(self):
        self.callbacks = {}
        self.next_id = 0
        self.fail_add = self.fail_remove = False

    def add(self, period, callback):
        if self.fail_add:
            raise RuntimeError('secret error detail must not be logged')
        self.next_id += 1
        self.callbacks[self.next_id] = callback
        return self.next_id

    def remove(self, key):
        if self.fail_remove:
            raise RuntimeError('injected remove failure')
        del self.callbacks[key]


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.pair = self.folder / 'pair.json'
        self.origin = 'chrome-extension://' + 'a' * 32
        self.token = 'b' * 40
        self.pair.write_text(json.dumps(dict(origin=self.origin, token=self.token)))
        self.timers = Timers()
        package, api, om, cmds = [types.ModuleType(n) for n in
                                ('maya', 'maya.api', 'maya.api.OpenMaya', 'maya.cmds')]
        package.api, package.cmds, api.OpenMaya = api, cmds, om
        om.MTimerMessage = types.SimpleNamespace(addTimerCallback=self.timers.add)
        om.MMessage = types.SimpleNamespace(removeCallback=self.timers.remove)
        cmds.control = lambda *a, **k: False
        self.modules = patch.dict(sys.modules, {'maya': package, 'maya.api': api,
                                                'maya.api.OpenMaya': om, 'maya.cmds': cmds})
        self.modules.start()
        self.previous_state = bridge._STATE
        self.previous_config = bridge.PORT, bridge.PAIR, bridge.ORIGINALS
        bridge._STATE = {}
        importlib.reload(bridge)
        self.config()
        self.resources = []

    def config(self, port=0):
        bridge.PORT, bridge.PAIR, bridge.ORIGINALS = port, self.pair, self.folder / 'originals'

    def start(self):
        result = bridge.start(show_ui=False)
        rec = bridge._STATE['receiver']
        if rec and rec not in self.resources:
            self.resources.append(rec)
        return result

    def health(self, rec, origin=None, token=None):
        c = http.client.HTTPConnection('127.0.0.1', rec.server.server_port, timeout=3)
        try:
            c.request('POST', '/v1/health', body=b'{}', headers={
                'Origin': origin or self.origin,
                'Authorization': 'Bearer ' + (token if token is not None else self.token)})
            r = c.getresponse()
            r.read()
            return r.status
        finally:
            c.close()

    def tearDown(self):
        try:
            self.timers.fail_remove = False
            bridge.stop(show_ui=False)
            for rec in self.resources:
                if rec.thread.is_alive():
                    rec.close()
        finally:
            bridge._STATE = self.previous_state
            bridge.PORT, bridge.PAIR, bridge.ORIGINALS = self.previous_config
            self.modules.stop()
            self.temp.cleanup()

    def test_ten_plain_reloads_preserve_one_socket_and_callback(self):
        self.start()
        state, rec, timer = bridge._STATE, bridge._STATE['receiver'], bridge._STATE['timer']
        for _ in range(10):
            importlib.reload(bridge)
            self.config()
            self.assertIs(bridge._STATE, state)
            self.start()
            self.assertIs(bridge._STATE['receiver'], rec)
            self.assertEqual(bridge._STATE['timer'], timer)
            self.assertEqual(len(self.timers.callbacks), 1)
            self.assertEqual(self.health(rec), 200)
        with patch.object(bridge, '_tick') as current_tick:
            self.timers.callbacks[timer](0.4, 0)
            current_tick.assert_called_once_with(0.4, 0, None)
        self.assertEqual(bridge.diagnostics()['ticks'], 1)

    def test_stop_reload_start_same_port_three_cycles(self):
        self.start()
        port = bridge._STATE['receiver'].server.server_port
        for _ in range(3):
            old = bridge._STATE['receiver']
            bridge.stop(show_ui=False)
            self.assertFalse(old.thread.is_alive())
            self.assertEqual(old.server.fileno(), -1)
            self.assertFalse(self.timers.callbacks)
            importlib.reload(bridge)
            self.config(port)
            self.assertTrue(self.start()['dispatch_enabled'])
            self.assertEqual(self.health(bridge._STATE['receiver']), 200)

    def test_timer_failure_closes_new_socket_and_retry_recovers(self):
        created = []
        def factory(*a, **k):
            rec = Receiver(*a, **k)
            created.append(rec)
            return rec
        self.timers.fail_add = True
        with patch.object(bridge, 'Receiver', side_effect=factory):
            result = self.start()
        self.assertEqual(result['last_error']['phase'], 'timer_register')
        self.assertNotIn('secret error detail', json.dumps(result))
        self.assertFalse(created[0].thread.is_alive())
        self.assertEqual(created[0].server.fileno(), -1)
        self.assertIsNone(bridge._STATE['receiver'])
        self.timers.fail_add = False
        self.assertTrue(self.start()['dispatch_enabled'])

    def test_remove_failure_still_closes_receiver_and_keeps_handle_for_retry(self):
        self.start()
        rec, timer = bridge._STATE['receiver'], bridge._STATE['timer']
        callback = self.timers.callbacks[timer]
        self.timers.fail_remove = True
        result = bridge.stop(show_ui=False)
        self.assertEqual(result['last_error']['phase'], 'timer_remove')
        self.assertFalse(rec.thread.is_alive())
        self.assertIsNone(bridge._STATE['receiver'])
        self.assertEqual(bridge._STATE['timer'], timer)
        with patch.object(bridge, '_tick') as tick:
            callback(0.4, 0)
            tick.assert_not_called()
        self.assertFalse(self.start()['receiver_present'])
        self.timers.fail_remove = False
        self.assertTrue(self.start()['dispatch_enabled'])
        self.assertEqual(len(self.timers.callbacks), 1)

    def test_close_failure_keeps_resource_for_retry(self):
        self.start()
        rec = bridge._STATE['receiver']
        with patch.object(rec, 'close', side_effect=RuntimeError('injected close failure')):
            result = bridge.stop(show_ui=False)
        self.assertTrue(result['cleanup_pending'])
        self.assertFalse(result['receiver_present'])
        self.assertIs(bridge._STATE['pending_receiver'], rec)
        self.assertTrue(self.start()['dispatch_enabled'])
        self.assertFalse(rec.thread.is_alive())
        self.assertIsNone(bridge._STATE['pending_receiver'])

    def test_foreign_listener_is_not_closed_or_taken_over(self):
        foreign = Receiver(self.origin, self.token, port=0)
        self.resources.append(foreign)
        self.config(foreign.server.server_port)
        result = self.start()
        self.assertEqual(result['last_error']['phase'], 'receiver_bind')
        self.assertTrue(foreign.thread.is_alive())
        self.assertEqual(self.health(foreign), 200)
        foreign.close()
        self.assertTrue(self.start()['dispatch_enabled'])

    def test_invalid_pair_is_classified_without_secret_or_resource(self):
        for raw in ('{secret-malformed-json', json.dumps({'origin': self.origin, 'token': 'secret'})):
            self.pair.write_text(raw)
            result = self.start()
            self.assertEqual(result['last_error']['phase'], 'pair_config')
            self.assertNotIn('secret', json.dumps(result))
            self.assertIsNone(bridge._STATE['receiver'])
            self.assertFalse(self.timers.callbacks)
        self.pair.unlink()
        self.assertEqual(self.start()['last_error']['exception'], 'FileNotFoundError')

    def test_double_start_stop_and_authentication(self):
        self.start()
        rec = bridge._STATE['receiver']
        self.start()
        self.assertIs(bridge._STATE['receiver'], rec)
        self.assertEqual(len(self.timers.callbacks), 1)
        self.assertEqual(self.health(rec), 200)
        self.assertEqual(self.health(rec, token='wrong'), 403)
        self.assertEqual(self.health(rec, origin='https://example.org'), 403)
        bridge.stop(show_ui=False)
        bridge.stop(show_ui=False)
        self.assertFalse(self.timers.callbacks)

    def test_legacy_timer_is_replaced_only_on_explicit_start(self):
        self.start()
        old, timer = bridge._STATE['receiver'], bridge._STATE['timer']
        bridge._STATE['timer_callback'] = None
        importlib.reload(bridge)
        self.config()
        self.assertTrue(old.thread.is_alive())
        self.start()
        self.assertFalse(old.thread.is_alive())
        self.assertNotIn(timer, self.timers.callbacks)
        self.assertEqual(len(self.timers.callbacks), 1)

    def test_stale_callback_and_worker_queue_are_isolated(self):
        self.start()
        callback = self.timers.callbacks[bridge._STATE['timer']]
        previous_queue = bridge._STATE['ready']
        bridge.stop(show_ui=False)
        self.start()
        with patch.object(bridge, '_tick') as tick:
            callback(0.4, 0)
            tick.assert_not_called()
        with patch.object(bridge, 'blender_executable', return_value=None):
            bridge._convert_in_worker('old', Path('old.glb'), self.folder, previous_queue)
        self.assertFalse(previous_queue.empty())
        self.assertTrue(bridge._STATE['ready'].empty())

    def test_timer_tick_error_is_recorded_without_killing_http(self):
        self.start()
        with patch.object(bridge, '_tick', side_effect=RuntimeError('secret exception detail')):
            self.timers.callbacks[bridge._STATE['timer']](0.4, 0)
        result = bridge.diagnostics()
        self.assertEqual(result['last_error']['phase'], 'timer_tick')
        self.assertNotIn('secret exception detail', json.dumps(result))
        self.assertEqual(self.health(bridge._STATE['receiver']), 200)

    def test_http_thread_start_failure_releases_bound_socket(self):
        with socket.socket() as reservation:
            reservation.bind(('127.0.0.1', 0))
            port = reservation.getsockname()[1]
        with patch('mesh_scout_receiver.threading.Thread.start', side_effect=RuntimeError('no thread')):
            with self.assertRaises(RuntimeError):
                Receiver(self.origin, self.token, port=port)
        rec = Receiver(self.origin, self.token, port=port)
        self.resources.append(rec)
        self.assertEqual(self.health(rec), 200)


if __name__ == '__main__':
    unittest.main()
