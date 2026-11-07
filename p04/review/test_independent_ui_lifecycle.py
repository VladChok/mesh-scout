"""Owned-widget and companion lifecycle probes; no actual Maya GUI claim."""
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

P04=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(P04),str(Path(__file__).resolve().parent)]
import adapter
import test_independent_boundary as boundary
from ui import maya_panel

class Widget:
    def __init__(self,owner=None):self.owner=owner
    def property(self,key):return self.owner
    def setProperty(self,key,value):self.owner=value

class UICommands:
    def __init__(self):self.widgets={};self.deleted=[]
    def window(self,name,**kw):
        if kw.get('exists'):return name in self.widgets
        self.widgets[name]=Widget();return name
    def toolBar(self,name,**kw):return self.window(name,**kw)
    def deleteUI(self,name):self.deleted.append(name);self.widgets.pop(name,None)
    def shelfLayout(self,name,**kw):return name
    def shelfButton(self,**kw):raise RuntimeError('controlled toolbar creation failure')

class WidgetLifecycle(unittest.TestCase):
    def setUp(self):
        self.cmds=UICommands();self.removed=[]
        maya=types.ModuleType('maya');maya.__path__=[];maya.cmds=self.cmds
        self.patches=[patch.dict(sys.modules,{'maya':maya,'maya.cmds':self.cmds}),patch.object(maya_panel,'_widget',lambda name:self.cmds.widgets.get(name)),patch.object(maya_panel,'_panel',None),patch.object(maya_panel,'_entry_owned',False),patch.object(maya_panel,'_entry_token',None)]
        for item in self.patches:item.start()
    def tearDown(self):
        for item in reversed(self.patches):item.stop()
    def test_stale_panel_does_not_delete_foreign_replacement(self):
        panel=maya_panel.Panel.__new__(maya_panel.Panel)
        panel.cmds=self.cmds;panel.om=types.SimpleNamespace(MMessage=types.SimpleNamespace(removeCallback=self.removed.append));panel.timer=7;panel.token='old'
        self.cmds.widgets[maya_panel.WINDOW]=Widget('foreign')
        self.cmds.widgets[maya_panel.REPORT]=Widget('old')
        panel.destroy()
        self.assertIn(maya_panel.WINDOW,self.cmds.widgets);self.assertNotIn(maya_panel.REPORT,self.cmds.widgets)
        self.assertEqual(self.removed,[7]);self.assertNotIn(maya_panel.WINDOW,self.cmds.deleted)
    def test_stale_toolbar_flag_does_not_delete_foreign_replacement(self):
        maya_panel._entry_owned=True;maya_panel._entry_token='old'
        self.cmds.widgets[maya_panel.TOOLBAR]=Widget('foreign')
        self.cmds.widgets[maya_panel.CONTAINER]=Widget('foreign')
        maya_panel.remove_session_entry()
        self.assertEqual(self.cmds.deleted,[])
    def test_failed_partial_toolbar_can_be_cleaned_without_unrelated_ui(self):
        self.cmds.widgets['unrelated']=Widget('other')
        with self.assertRaisesRegex(RuntimeError,'controlled toolbar'):maya_panel.add_session_entry(lambda:None)
        maya_panel.close_all()
        self.assertNotIn(maya_panel.CONTAINER,self.cmds.widgets)
        self.assertIn('unrelated',self.cmds.widgets)

class CompanionLifecycle(unittest.TestCase):
    write=boundary.Boundaries.write
    def setUp(self):
        boundary.Boundaries.setUp(self)
        self.receiver.origin='chrome-extension://'+'a'*32;self.receiver.token='review_'+'x'*40
        self.original=lambda jid:None;self.receiver.write_receipt=self.original
        self.services=[]
    def tearDown(self):
        for service in self.services:
            if service.thread.is_alive():service.close()
        boundary.Boundaries.tearDown(self)
    def attach(self):
        service=adapter.attach(self.receiver,lambda binding,cancel:{'status':'HOLD'},port=0)
        self.assertNotIn(service.server.server_port,(17553,17556,17557));self.services.append(service)
        return service
    def test_close_allows_fresh_attach_without_adopting_old_jobs(self):
        first=self.attach();first.close()
        self.assertFalse(hasattr(self.receiver,'_p04_companion'))
        self.assertIs(self.receiver.write_receipt,self.original)
        second=self.attach();self.assertEqual(second.companion.ledger.rows,{})
    def test_close_preserves_later_foreign_owner_and_writer(self):
        service=self.attach();foreign=object();writer=lambda jid:None
        self.receiver._p04_companion=foreign;self.receiver.write_receipt=writer
        service.close()
        self.assertIs(self.receiver._p04_companion,foreign);self.assertIs(self.receiver.write_receipt,writer)

if __name__=='__main__':unittest.main(verbosity=2)
