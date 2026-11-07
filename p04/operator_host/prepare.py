"""Generate reviewable script/shelf bytes only. Does not install, load or run them."""
import hashlib
import json
from pathlib import Path
import re

from .config import RUNTIME_FILES


def render(config_path,config_sha256,runtime_root,runtime_code,*,config_bytes=None):
    if (not Path(config_path).is_absolute() or not Path(runtime_root).is_absolute()
            or not re.fullmatch('[a-f0-9]{64}',config_sha256) or set(runtime_code)!=RUNTIME_FILES
            or any(not re.fullmatch('[a-f0-9]{64}',value) for value in runtime_code.values())):
        raise ValueError('HOLD_OPERATOR_GENERATOR')
    header='''"""Pinned Mesh Scout → FORGE operator entry. Explicit shelf action only."""
import ast, hashlib, importlib, importlib.abc, importlib.util, os, stat, sys, types
from pathlib import Path
'''
    settings='CONFIG='+repr(str(config_path))+'\nCONFIG_SHA='+repr(config_sha256)+'\nRUNTIME='+repr(str(runtime_root))+'\nPINS='+repr(dict(sorted(runtime_code.items())))+'\n'
    body=r'''
def _require(ok,code):
    if not ok:raise ValueError(code)

def _read(path):
    path=Path(path).absolute()
    _require(not str(path).startswith(('\\\\','//')) and '..' not in path.parts,'HOLD_OPERATOR_PATH')
    for part in [*reversed(path.parents),path]:
        info=part.lstat()
        _require(not stat.S_ISLNK(info.st_mode) and not (getattr(info,'st_file_attributes',0)&0x400),'HOLD_OPERATOR_PATH')
    return path.read_bytes()

def _source_graph():
    root=Path(RUNTIME)
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.suffix in ('.py','.pyc','.pyd')}
    _require(actual==set(PINS),'HOLD_OPERATOR_RUNTIME_INVENTORY')
    sources={name:_read(root/name) for name in PINS}
    _require(all(hashlib.sha256(raw).hexdigest()==PINS[name] for name,raw in sources.items()),'HOLD_OPERATOR_RUNTIME_PIN')
    _require(hashlib.sha256(_read(CONFIG)).hexdigest()==CONFIG_SHA,'HOLD_OPERATOR_CONFIG_PIN')
    graph={}
    for path,raw in sources.items():
        name=path[:-3].replace('/','.')
        if name.endswith('.__init__'):name=name[:-9]
        graph[name]=(root/path,raw,path.endswith('/__init__.py'))
    return graph

def _code_at(code,names):
    for name in names:
        matches=[part for part in code.co_consts if isinstance(part,types.CodeType) and part.co_name==name]
        _require(len(matches)==1,'HOLD_OPERATOR_LOADED_CODE');code=matches[0]
    return code

def _check_cache(graph):
    for name,(path,raw,package) in graph.items():
        module=sys.modules.get(name)
        if module is None:continue
        _require(getattr(module,'__file__',None) and os.path.samefile(module.__file__,path),'HOLD_OPERATOR_MODULE_COLLISION')
        compiled=compile(raw,str(path),'exec',dont_inherit=True,optimize=0)
        namespace=vars(module)
        def check_fn(fn,expected):
            if isinstance(fn,(staticmethod,classmethod)):fn=fn.__func__
            _require(isinstance(fn,types.FunctionType) and fn.__globals__ is namespace
                     and fn.__code__==expected and fn.__code__.co_linetable==expected.co_linetable
                     and os.path.samefile(fn.__code__.co_filename,path),'HOLD_OPERATOR_LOADED_CODE')
        for expected in compiled.co_consts:
            if not isinstance(expected,types.CodeType) or expected.co_name.startswith('<'):continue
            value=namespace.get(expected.co_name)
            if expected.co_flags & 2:check_fn(value,expected)
            else:
                _require(isinstance(value,type) and value.__module__==name,'HOLD_OPERATOR_LOADED_CODE')
                for method in expected.co_consts:
                    if isinstance(method,types.CodeType) and not method.co_name.startswith('<'):
                        check_fn(vars(value).get(method.co_name),method)
        package_name=name if package else name.rpartition('.')[0]
        for node in ast.parse(raw).body:
            if not isinstance(node,ast.ImportFrom):continue
            target=importlib.util.resolve_name('.'*node.level+(node.module or ''),package_name) if node.level else node.module
            if target not in graph:continue
            for item in node.names:
                if node.module is None:wanted=sys.modules.get(target+'.'+item.name)
                else:
                    owner=sys.modules.get(target);wanted=getattr(owner,item.name,None) if owner else None
                _require(wanted is not None and namespace.get(item.asname or item.name) is wanted,'HOLD_OPERATOR_LOADED_ALIAS')

class _SourceLoader(importlib.abc.Loader):
    def __init__(self,item):self.path,self.raw,self.package=item
    def create_module(self,spec):return None
    def exec_module(self,module):
        module.__file__=str(self.path)
        if self.package:module.__path__=[str(self.path.parent)]
        exec(compile(self.raw,str(self.path),'exec',dont_inherit=True,optimize=0),module.__dict__)

class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self,graph):self.graph=graph
    def find_spec(self,fullname,path=None,target=None):
        if fullname not in self.graph:return None
        item=self.graph[fullname]
        return importlib.util.spec_from_loader(fullname,_SourceLoader(item),is_package=item[2])

def _invoke(action):
    graph=_source_graph();_check_cache(graph);finder=_Finder(graph)
    sys.meta_path.insert(0,finder)
    try:
        # Eagerly load lazy callback dependencies while the raw-source loader is
        # active. Never import worker.py here: it is a separate child entry.
        for name in ('adapter','pins','process_tree','runner','server','summary','ui','ui.controller','ui.maya_panel','operator_host','operator_host.config','operator_host.bootstrap'):
            importlib.import_module(name)
        _check_cache(graph)
        bootstrap=sys.modules['operator_host.bootstrap']
        if action=='open':return bootstrap.open_panel(CONFIG,CONFIG_SHA)
        if action=='disconnect':return bootstrap.disconnect()
        raise ValueError('HOLD_OPERATOR_OPERATION')
    finally:
        if finder in sys.meta_path:sys.meta_path.remove(finder)

def show():return _invoke('open')
def disconnect():return _invoke('disconnect')
'''
    script=(header+settings+body).encode('utf8')
    config_raw=Path(config_path).read_bytes() if config_bytes is None else config_bytes
    if not isinstance(config_raw,bytes):raise ValueError('HOLD_OPERATOR_GENERATOR_CONFIG')
    if hashlib.sha256(config_raw).hexdigest()!=config_sha256:raise ValueError('HOLD_OPERATOR_GENERATOR_CONFIG')
    cfg=json.loads(config_raw)
    destination=Path(cfg['scripts_root'])/'mesh_scout_forge_p04.py'
    if not destination.is_absolute():raise ValueError('HOLD_OPERATOR_GENERATOR_CONFIG')
    script_pin=hashlib.sha256(script).hexdigest()
    def shelf_action(action):
        # Do not ordinary-import an outer entry which might already be cached by
        # another tool or have stale .pyc. Execute only these exact sealed bytes.
        return '\n'.join([
            'from pathlib import Path', 'import hashlib',
            'path=Path('+repr(str(destination))+')', 'raw=path.read_bytes()',
            "if hashlib.sha256(raw).hexdigest()!="+repr(script_pin)+": raise ValueError('HOLD_OPERATOR_ENTRY_PIN')",
            "scope={'__name__':'mesh_scout_p04_shelf_action','__file__':str(path)}",
            "exec(compile(raw,str(path),'exec',dont_inherit=True,optimize=0),scope)",
            'scope['+repr(action)+']()',
        ])
    def mel_quote(value):return json.dumps(value,ensure_ascii=True)
    owner_tag='mesh-scout-forge-p04:'+script_pin
    style_prefix='from PySide6 import QtCore\nimport maya.cmds as cmds\n_shelf = "'
    style_suffix=('"\n_tag = '+repr(owner_tag)+'\n'
        'def _apply(shelf=_shelf, tag=_tag, cmds=cmds):\n'
        '    if cmds.shelfLayout(shelf, exists=True) and cmds.shelfLayout(shelf, query=True, docTag=True) == tag:\n'
        '        cmds.shelfLayout(shelf, edit=True, style="textOnly", cellWidthHeight=(100,32), height=40)\n'
        '        for child in cmds.shelfLayout(shelf, query=True, childArray=True) or []:\n'
        '            if cmds.shelfButton(child, exists=True) and cmds.shelfButton(child, query=True, docTag=True) == tag:\n'
        '                cmds.shelfButton(child, edit=True, style="textOnly", width=100, height=32)\n'
        'QtCore.QTimer.singleShot(0, _apply)')
    style_expression=mel_quote(style_prefix)+' + encodeString($p04Shelf) + '+mel_quote(style_suffix)
    shelf='''// Explicit owner-loaded shelf. No autoload, saveShelf, userSetup or scene operations.
global proc shelf_MeshScout_FORGE () {
    global string $gBuffStr;
    global string $gBuffStr0;
    global string $gBuffStr1;
    string $p04Shelf = `setParent -query`;
    shelfLayout -edit -docTag %s $p04Shelf;
    shelfButton -label "FORGE" -style "textOnly" -width 100 -height 32 -docTag %s -annotation "Mesh Scout -> FORGE: connect before a new import" -sourceType "python" -command %s;
    shelfButton -label "Disconnect" -style "textOnly" -width 100 -height 32 -docTag %s -annotation "Disconnect FORGE after its active work ends" -sourceType "python" -command %s;
    // Maya's addNewShelfTab reapplies the global layout style after this proc.
    // Restore only this new owned shelf after the native loader returns.
    string $p04StylePython = (%s);
    python ("exec(\\\"" + encodeString($p04StylePython) + "\\\", {})");
}
''' % (mel_quote(owner_tag),mel_quote(owner_tag),mel_quote(shelf_action('show')),mel_quote(owner_tag),mel_quote(shelf_action('disconnect')),style_expression)
    return {'mesh_scout_forge_p04.py':script,'shelf_MeshScout_FORGE.mel':shelf.encode('utf8')}


def hashes(files):
    return {name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}
