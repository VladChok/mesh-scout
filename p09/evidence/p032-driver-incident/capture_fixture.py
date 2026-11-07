"""Disposable static Qt window for ONE supported read-only capture. Not launched here."""
from pathlib import Path
import json,os,sys,time
ROOT=Path(__file__).resolve().parent/'selfcheck-runtime'
TITLE='MeshScout provider self-check 6687186704'
assert Path(os.environ['P032_CAPTURE_SELFTEST_ROOT']).resolve()==ROOT
for name in ('LOCALAPPDATA','APPDATA','TEMP','TMP','MAYA_APP_DIR'):
    assert Path(os.environ[name]).resolve().is_relative_to(ROOT),'DISPOSABLE_ENV_REQUIRED'
assert os.environ.get('MAYA_SKIP_USERSETUP_PY')=='1'
assert ROOT.is_dir()
def save(name,value):
    with (ROOT/name).open('x',encoding='utf8') as stream:json.dump(value,stream,indent=2)
save('attempt.json',{'authority':6687186704,'pid':os.getpid(),'one_run':True,'started_monotonic':time.monotonic()})
from PySide6 import QtCore,QtWidgets
assert not any(n=='maya' or n.startswith('maya.') for n in sys.modules),'NO_MAYA_MODULES_ALLOWED'
assert QtWidgets.QApplication.instance() is None,'FRESH_PROCESS_REQUIRED'
app=QtWidgets.QApplication([])
app.setApplicationName('MeshScoutDisposableCaptureControl')
started=time.monotonic();painted=False
def state():
    handle=window.windowHandle()
    return {'pid':os.getpid(),'title':TITLE,'monotonic_time':time.monotonic(),'isVisible':window.isVisible(),'isExposed':bool(handle and handle.isExposed()),'isMinimized':window.isMinimized(),'isActiveWindow':window.isActiveWindow(),'windowState':str(window.windowState()),'width':window.width(),'height':window.height(),'Qt_version':QtCore.qVersion(),'no_input_requested':True,'activate_calls':0,'Maya_modules_loaded':False}
def ready():
    observed=state();observed['first_paint_completed']=True
    save('ready.json',observed)
    if observed['isActiveWindow']:
        try:save('unexpected-active.json',{'status':'HOLD_UNEXPECTED_FIXTURE_ACTIVATION','monotonic_time':time.monotonic()})
        finally:window.close();app.quit()
class StaticWindow(QtWidgets.QWidget):
    def paintEvent(self,event):
        global painted
        super().paintEvent(event)
        if not painted:
            painted=True;QtCore.QTimer.singleShot(0,ready)
window=StaticWindow()
window.setWindowTitle(TITLE)
window.setWindowFlag(QtCore.Qt.WindowType.WindowDoesNotAcceptFocus,True)
window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating,True)
window.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
window.setFixedSize(420,180)
layout=QtWidgets.QVBoxLayout(window)
label=QtWidgets.QLabel('CAPTURE SELF-CHECK\nSynthetic content only\nNo input needed — auto-closes in 60 seconds')
label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
label.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
label.setStyleSheet('background:#12354a;color:#ffffff;font-size:18px;padding:12px;border:8px solid #44cc88;')
layout.addWidget(label)
deadline=QtCore.QTimer(app);deadline.setSingleShot(True)
def finish():
    try:save('before-exit.json',state())
    finally:window.close();app.quit()
deadline.timeout.connect(finish);deadline.start(60000)
window.show() # No raise(), activateWindow(), requestActivate(), input or screen capture.
code=app.exec()
save('exit.json',{'exit_code':code,'elapsed_seconds':time.monotonic()-started,'normal_exit':True,'input_actions':0,'primary_actions':0})
sys.exit(code)
