from pathlib import Path
import ast, unittest
p=Path(__file__).resolve().parents[1]/'payload/addon/__init__.py'
s=p.read_text('utf-8')
class AddonStaticTest(unittest.TestCase):
    def test_autostart_binds_to_existing_127_bridge_only(self):
        ast.parse(s)
        self.assertIn('def _autostart_receiver()',s)
        self.assertIn("_autostart_config()",s)
        self.assertIn("bpy.app.timers.register(_autostart_receiver",s)
        self.assertIn("bl_idname = 'mesh_scout.toggle_autostart'",s)
        self.assertNotIn('0.0.0.0',s)
    def test_no_auto_save(self):
        self.assertNotIn('bpy.ops.wm.save_as_mainfile(',s)
if __name__=='__main__': unittest.main()
