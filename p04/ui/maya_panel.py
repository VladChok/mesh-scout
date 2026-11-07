"""Native Maya controls only. Scene, shelf files and preferences are never written."""
from .controller import report_text
from adapter import require
from uuid import uuid4
import time

WINDOW = 'meshScoutP04InspectorWindow'
REPORT = 'meshScoutP04ReportWindow'
TOOLBAR = 'meshScoutP04SessionToolbar'
CONTAINER = 'meshScoutP04SessionContainer'
_panel = None
_entry_owned = False
_entry_token = None
_entry_button = None


def _widget(name):
    import maya.OpenMayaUI as mui
    from PySide6 import QtWidgets
    from shiboken6 import wrapInstance
    pointer = mui.MQtUtil.findWindow(name) or mui.MQtUtil.findControl(name) or mui.MQtUtil.findLayout(name)
    return wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None


def _stamp(name, token):
    widget = _widget(name)
    require(widget is not None, 'HOLD_UI_WIDGET')
    widget.setProperty('meshScoutP04Owner', token)


def _owns(name, token):
    widget = _widget(name)
    return bool(widget is not None and widget.property('meshScoutP04Owner') == token)


class Panel:
    def __init__(self, controller, *, title='Mesh Scout → FORGE · P04 ISOLATED QA', context_label='P04 ISOLATED QA', connection_label='Локальный QA-хост'):
        import maya.cmds as cmds
        import maya.api.OpenMaya as om
        self.cmds, self.om, self.controller, self.timer = cmds, om, controller, None
        self.controls, self.job_ids = {}, []
        self.token = uuid4().hex
        self.report_owned = False
        self.context_label,self.connection_label=context_label,connection_label
        self.last_refresh = time.monotonic()
        require(not cmds.window(WINDOW, exists=True), 'HOLD_UI_NAME_COLLISION')
        cmds.window(WINDOW, title=title, widthHeight=(420, 475), sizeable=True, closeCommand=self.close)
        _stamp(WINDOW, self.token)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=8, columnAttach=('both', 12))
        self.controls['connection'] = cmds.text(label='Проверка локального хоста…', align='left')
        cmds.text(label='Подтверждённый импорт', align='left')
        self.controls['jobs'] = cmds.optionMenu(label='', changeCommand=self.select)
        self.controls['mode'] = cmds.text(label='Нужен новый завершённый импорт Clean или Raw.', align='left', wordWrap=True)
        self.controls['status'] = cmds.text(label='Нет нового подтверждённого импорта', align='left', wordWrap=True)
        self.controls['inspect'] = cmds.button(label='Проверить в FORGE', height=34, enable=False, command=self.inspect)
        cmds.rowLayout(numberOfColumns=3, adjustableColumn=3, columnWidth3=(108, 108, 168))
        self.controls['cancel'] = cmds.button(label='Отменить', enable=False, command=self.cancel)
        self.controls['report'] = cmds.button(label='Открыть отчёт', enable=False, command=self.report)
        cmds.button(label='Обновить', command=lambda *_: self.controller.refresh())
        cmds.setParent('..')
        self.controls['summary'] = cmds.scrollField(editable=False, wordWrap=True, height=150, text='Диагностический отчёт ещё не подтверждён.')
        cmds.frameLayout(label='Job и SHA · подробности', collapsable=True, collapse=True, marginWidth=6, marginHeight=6)
        self.controls['details'] = cmds.scrollField(editable=False, wordWrap=True, height=115, text='—')
        cmds.setParent('..')
        cmds.text(label='Только исходный GLB. Приёмка ассета и топологии: NOT_VERIFIED.', align='left', wordWrap=True)
        cmds.showWindow(WINDOW)
        self.timer = om.MTimerMessage.addTimerCallback(.4, self.tick)
        cmds.scriptJob(uiDeleted=[WINDOW, self.close], runOnce=True)
        self.controller.refresh()

    def _action(self, method):
        try:
            method()
        except Exception:
            # Closed backend operation remains HOLD; never execute fallback Maya work.
            self.controller.refresh()
        self.render()

    def inspect(self, *_):
        self._action(self.controller.inspect)

    def cancel(self, *_):
        self._action(self.controller.cancel)

    def select(self, *_):
        index = self.cmds.optionMenu(self.controls['jobs'], query=True, select=True) - 1
        if 0 <= index < len(self.job_ids):
            self._action(lambda: self.controller.select(self.job_ids[index]))

    def tick(self, *_):
        if not _owns(WINDOW, self.token):
            self.close(); return
        self.render()
        if time.monotonic()-self.last_refresh >= 2:
            self.controller.refresh()
            self.last_refresh = time.monotonic()
            self.render()  # Disabled state matches a pending receipt read immediately.

    def render(self):
        cmds, state = self.cmds, self.controller.snapshot()
        if not _owns(WINDOW, self.token):
            return
        cmds.text(self.controls['connection'], edit=True, label=self.connection_label+' подключён' if state['connected'] else 'HOLD · '+self.connection_label+' недоступен')
        rows = state['rows']; ids = [row['job_uuid'] for row in rows]
        if ids != self.job_ids:
            for item in cmds.optionMenu(self.controls['jobs'], query=True, itemListLong=True) or []:
                cmds.deleteUI(item)
            self.job_ids = ids
            for row in rows:
                mode = 'Raw · PARTIAL' if row['maya_mode'] == 'raw_preserve' else 'Clean · receipt'
                cmds.menuItem(parent=self.controls['jobs'], label=mode+' · '+row['job_uuid'][:8]+' · '+row['source_glb_sha256'][:12])
            if not rows:
                cmds.menuItem(parent=self.controls['jobs'], label='Нет нового подтверждённого импорта')
        if state['selected'] in ids:
            cmds.optionMenu(self.controls['jobs'], edit=True, select=ids.index(state['selected'])+1)
        cmds.optionMenu(self.controls['jobs'], edit=True, enable=state['can_select'] and len(rows)>1)
        result = state['result']
        row = next((r for r in rows if r['job_uuid'] == state['selected']), None)
        mode = 'Выбери конкретный импорт.' if rows and row is None else 'Сначала выполни новый импорт; старые receipts не принимаются.'
        if row:
            mode = row['import_status']+' · '+row['import_result']+'\n'+('Raw сохраняет ограничения; это не Clean PASS.' if row['maya_mode']=='raw_preserve' else 'Clean receipt не доказывает manifold topology.')
        cmds.text(self.controls['mode'], edit=True, label=mode)
        label = state['label'] + (' · '+state['reason'] if state['reason'] and state['reason']!='HOLD_EXPIRED_RECEIPT' else '')
        cmds.text(self.controls['status'], edit=True, label=label)
        for name, key in [('inspect','can_inspect'),('cancel','can_cancel'),('report','can_report')]:
            cmds.button(self.controls[name], edit=True, enable=state[key], annotation='' if state[key] else label)
        full = report_text(result)
        summary = full.split('\nJob:',1)[0]
        cmds.scrollField(self.controls['summary'], edit=True, text=summary)
        details = '\n'.join(f'{key}: {row[key]}' for key in ['job_uuid','session_id','source_glb_sha256','receipt_sha256']) if row else '—'
        if state['reason']:details+='\nПричина: '+state['reason']
        if result and result.get('status') == 'PASS':
            details += '\n'+'\n'.join(f'{key}: {result[key]}' for key in ['inspection_sha256','diagnostic_sha256','manifest_sha256'])
        cmds.scrollField(self.controls['details'], edit=True, text=details)

    def report(self, *_):
        cmds, state = self.cmds, self.controller.snapshot()
        if not state['can_report']:
            return
        if cmds.window(REPORT, exists=True):
            require(_owns(REPORT, self.token), 'HOLD_UI_NAME_COLLISION')
            cmds.deleteUI(REPORT)
        cmds.window(REPORT, title='FORGE · Проверенный отчёт · '+self.context_label, widthHeight=(620, 520))
        _stamp(REPORT, self.token)
        cmds.paneLayout()
        cmds.scrollField(editable=False, wordWrap=True, text=report_text(state['result']))
        cmds.showWindow(REPORT)
        self.report_owned = True

    def close(self, *_):
        if self.timer is not None:
            self.om.MMessage.removeCallback(self.timer)
            self.timer = None

    def destroy(self):
        self.close()
        for name in (WINDOW, REPORT):
            if _owns(name, self.token):
                self.cmds.deleteUI(name)


def show(controller, **options):
    global _panel
    if _panel is not None:
        _panel.destroy()
    candidate = Panel.__new__(Panel)
    try:
        candidate.__init__(controller,**options)
    except BaseException:
        if hasattr(candidate, 'token'):
            candidate.destroy()
        raise
    _panel = candidate
    return _panel


def add_session_entry(open_panel):
    """Dedicated temporary toolbar; never touches Maya's main shelf or saveShelf."""
    import maya.cmds as cmds
    global _entry_owned, _entry_token, _entry_button
    if _entry_owned:
        remove_session_entry()
    require(not cmds.toolBar(TOOLBAR, exists=True) and not cmds.window(CONTAINER, exists=True), 'HOLD_UI_NAME_COLLISION')
    cmds.window(CONTAINER, title='P04 ISOLATED QA session tools container')
    _entry_token = uuid4().hex
    _stamp(CONTAINER, _entry_token)
    _entry_owned = True
    try:
        shelf = cmds.shelfLayout('meshScoutP04SessionShelf', height=40)
        _entry_button = cmds.shelfButton(parent=shelf, label='FORGE', imageOverlayLabel='FORGE',
                         annotation='Открыть Mesh Scout → FORGE · только текущая QA-сессия', command=lambda *_: open_panel())
        cmds.toolBar(TOOLBAR, area='top', content=shelf, label='P04 ISOLATED QA · Session tools')
        _stamp(TOOLBAR, _entry_token)
    except BaseException:
        remove_session_entry()
        raise
    return TOOLBAR


def remove_session_entry():
    import maya.cmds as cmds
    global _entry_owned, _entry_token
    if not _entry_owned:
        return
    if _owns(TOOLBAR, _entry_token):
        cmds.deleteUI(TOOLBAR)
    if _owns(CONTAINER, _entry_token):
        cmds.deleteUI(CONTAINER)
    _entry_owned = False
    _entry_token = None


def close_all():
    global _panel
    if _panel is not None:
        _panel.destroy()
        _panel = None
    remove_session_entry()
