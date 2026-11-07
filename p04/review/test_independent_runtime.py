"""Independent exact-runtime and contained-process tests, no Maya/Blender execution."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04))
import pins
from adapter import read_file
from process_tree import execute

class Runtime(unittest.TestCase):
    @unittest.skipUnless(os.name=='nt','Windows junction test')
    def test_real_junction_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory(dir=P04/'review') as tmp:
            root=Path(tmp);target=root/'target';target.mkdir();(target/'payload.glb').write_bytes(b'private')
            link=root/'junction'
            quote=lambda value:"'"+str(value).replace("'","''")+"'"
            result=subprocess.run(['powershell','-NoProfile','-Command','New-Item -ItemType Junction -Path '+quote(link)+' -Target '+quote(target)+' | Out-Null'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            try:
                with self.assertRaisesRegex(ValueError,'HOLD_LOCAL_PATH'):read_file(link/'payload.glb',1024)
            finally:os.rmdir(link)

    def test_release_inventory_and_actual_code(self):
        release=P04.parents[1]/'rc02-verified'
        self.assertEqual(pins.verify_release(release),release)
        with tempfile.TemporaryDirectory(dir=P04/'review') as tmp:
            root=Path(tmp)/'release'
            shutil.copytree(release,root)
            self.assertEqual(pins.verify_release(root),root)
            shadow=root/'maya-toolkit'/'scripts'/'subprocess.py'
            shadow.write_text('raise RuntimeError("unreviewed shadow")',encoding='utf8')
            with self.assertRaisesRegex(ValueError,'HOLD_RC_INVENTORY'):pins.verify_release(root)
            shadow.unlink()
            changed=root/'maya-toolkit'/'scripts'/'maya_toolkit'/'forge'/'project.py'
            original=changed.read_bytes();changed.write_bytes(original+b'\n# tamper\n')
            with self.assertRaisesRegex(ValueError,'HOLD_RC_PIN'):pins.verify_release(root)
            changed.write_bytes(original)
            manifest=root/'RC02_Manifest.json'
            manifest.write_bytes(manifest.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'HOLD_RC_PIN'):pins.verify_release(root)

    def containment(self,cancelled):
        with tempfile.TemporaryDirectory(dir=P04/'review') as tmp:
            root=Path(tmp);started=root/'started';escaped=root/'escaped'
            nested=root/'nested.py'
            nested.write_text('from pathlib import Path\nimport time\nPath('+repr(str(started))+').write_text("started")\ntime.sleep(1.4)\nPath('+repr(str(escaped))+').write_text("escaped")\n',encoding='utf8')
            child=root/'child.py'
            child.write_text('import sys,subprocess,time\nassert sys.stdin.buffer.readline()==b"P04_GO\\n"\nsubprocess.Popen([sys.executable,"-B",'+repr(str(nested))+'])\ntime.sleep(15)\n',encoding='utf8')
            cancel=threading.Event()
            timer=None
            if cancelled:
                timer=threading.Timer(.5,cancel.set);timer.start()
            try:
                with self.assertRaisesRegex(ValueError,'HOLD_CANCELLED' if cancelled else 'HOLD_TIMEOUT'):
                    execute([sys.executable,'-I','-B',str(child)],cwd=root,env=dict(os.environ),cancel=cancel,timeout=.6 if not cancelled else 5)
            finally:
                if timer:timer.cancel()
            self.assertTrue(started.exists(),'Nested process must actually run before test kills its tree')
            time.sleep(1.5)
            self.assertFalse(escaped.exists(),'Descendant survived containment close')

    def test_timeout_kills_actual_descendant(self):self.containment(False)
    def test_cancel_kills_actual_descendant(self):self.containment(True)

if __name__=='__main__':unittest.main(verbosity=2)
