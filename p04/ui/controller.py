"""Async presentation model for an existing trusted companion, independent of Maya."""
import copy
import re
import threading

from adapter import Companion, WIRE, require


LABELS = {'READY':'Готов к отдельной проверке исходного GLB', 'RUNNING':'FORGE проверяет копию в изолированном QA',
          'PASS':'Диагностический пакет проверен', 'HOLD':'HOLD · Проверка не подтверждена',
          'NO_RECEIPT':'Нет нового подтверждённого импорта', 'DISCONNECTED':'Локальный хост недоступен'}


def report_text(result):
    """Inert text from retained, validated result. No path opener or executable."""
    if not result or result.get('status') != 'PASS':
        return 'Диагностический отчёт ещё не подтверждён.'
    lines = ['FORGE · Только диагностика', result['import_status'],
             'Приёмка ассета, топологии и художественного результата: NOT_VERIFIED']
    summary = result['summary']
    for key, label in [('vertices','Вершины'), ('triangles','Треугольники'), ('texture_count','Текстуры')]:
        if key in summary['source']:
            lines.append(f"{label}: {summary['source'][key]}")
    for key, label in [('uv','UV'), ('world_corner_error_cm','Ошибка world corners, см'),
                       ('max_uv_error','Максимальная ошибка UV'), ('min_normal_dot','Минимальный dot нормалей')]:
        if key in summary['comparison']:
            lines.append(f"{label}: {summary['comparison'][key]}")
    issues = summary.get('issues')
    if issues is None:
        lines.append('Замечания сканирования: NOT_VERIFIED')
    else:
        lines.append('Замечания сканирования: ' + str(issues['count']))
        if issues['codes']:
            lines.append('Коды: ' + ', '.join(issues['codes']))
        if not issues['codes_complete']:
            lines.append('Показан ограниченный список безопасных кодов.')
    lines += ['Кадров: ' + str(result['images']), 'Job: ' + result['job_uuid'],
              'Исходный GLB SHA: ' + result['source_glb_sha256'], 'Receipt SHA: ' + result['receipt_sha256'],
              'Отчёт SHA: ' + result['inspection_sha256'], 'Диагностика SHA: ' + result['diagnostic_sha256'],
              'Манифест SHA: ' + result['manifest_sha256']]
    return '\n'.join(lines)


class Controller:
    def __init__(self, companion, *, receiver_live):
        require(type(companion) is Companion and callable(receiver_live), 'HOLD_UI_CONTEXT')
        self.companion, self.receiver_live = companion, receiver_live
        self.lock = threading.RLock()
        self.selected, self.binding, self.result = None, None, None
        self.rows, self.problem, self.connected = [], None, False
        self.working, self.closed = False, False
        self.worker = None

    def _rows(self):
        # Only observer-created ledger rows. Never observe/adopt jobs or disk files here.
        with self.companion.ledger.lock:
            return [copy.deepcopy(row['binding']) for row in self.companion.ledger.rows.values()]

    def select(self, job_uuid):
        with self.lock:
            require(not self.closed and not self.working and self.companion.active is None, 'HOLD_UI_BUSY')
            rows = self._rows()
            require(any(row['job_uuid'] == job_uuid for row in rows), 'HOLD_UI_SELECTION')
            self.selected, self.binding, self.result = job_uuid, None, None
        return self.refresh()

    def _submit(self, action):
        with self.lock:
            if self.closed or self.working:
                return False
            self.working = True
            def work():
                try:
                    action()
                except Exception as exc:
                    code = str(exc)
                    with self.lock:
                        self.problem = code if re.fullmatch('HOLD_[A-Z0-9_]{1,96}', code) else 'HOLD_UI_UNCONFIRMED'
                        self.result = None
                finally:
                    with self.lock:
                        self.working = False
            self.worker = threading.Thread(target=work, daemon=True)
            self.worker.start()
            return True

    def _refresh(self):
        connected = bool(self.receiver_live())
        rows = self._rows()
        with self.lock:
            self.connected, self.rows = connected, rows
            if self.selected is None and len(rows) == 1:
                self.selected = rows[0]['job_uuid']
            binding = next((row for row in rows if row['job_uuid'] == self.selected), None)
            self.binding = binding
            self.problem = None
            active = self.companion.active
            owns_active = active is not None and active['job_uuid'] == self.selected
            if binding is None or not connected and not owns_active:
                self.result = None
                return
        result = self.companion.handle('status', {key:binding[key] for key in WIRE})
        with self.lock:
            self.result = result

    def refresh(self):
        return self._submit(self._refresh)

    def inspect(self):
        with self.lock:
            state = self.snapshot()
            require(state['can_inspect'], 'HOLD_UI_INSPECT_DISABLED')
            binding = copy.deepcopy(self.binding)
        def action():
            require(self.receiver_live(), 'HOLD_UI_DISCONNECTED')
            # Backend rechecks exact local terminal, original, receipt SHA and single-flight.
            result = self.companion.handle('inspect', {key:binding[key] for key in WIRE | {'receipt_sha256'}})
            with self.lock:
                self.result, self.problem = result, None
        return self._submit(action)

    def cancel(self):
        with self.lock:
            state = self.snapshot()
            require(state['can_cancel'], 'HOLD_UI_CANCEL_DISABLED')
            binding = copy.deepcopy(self.binding)
        def action():
            result = self.companion.handle('cancel', {key:binding[key] for key in WIRE | {'receipt_sha256'}})
            with self.lock:
                self.result, self.problem = result, None
        return self._submit(action)

    def snapshot(self):
        with self.lock:
            active = self.companion.active
            owns_active = active is not None and active['job_uuid'] == self.selected
            status = self.result.get('status') if self.result else 'HOLD' if self.problem else 'NO_RECEIPT' if self.connected else 'DISCONNECTED'
            busy = self.working or self.closed
            reason = self.problem or (self.result or {}).get('reason')
            label=LABELS.get(status,LABELS['HOLD'])
            if reason=='HOLD_EXPIRED_RECEIPT':label='Подтверждение импорта истекло. Выполни новый импорт, затем повтори проверку.'
            return dict(connected=self.connected, status=status, label='Проверка локального receipt…' if self.working else label,
                        reason=reason, rows=copy.deepcopy(self.rows), selected=self.selected,
                        result=copy.deepcopy(self.result), working=self.working,
                        can_inspect=not busy and self.connected and status == 'READY' and active is None,
                        can_cancel=not busy and owns_active,
                        can_report=not busy and status == 'PASS',
                        can_select=not busy and active is None)

    def close(self):
        with self.lock:
            require(not self.working and self.companion.active is None, 'HOLD_UI_BUSY')
            self.closed = True
