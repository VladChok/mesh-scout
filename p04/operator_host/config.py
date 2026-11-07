"""Closed, pinned local operator configuration. Never a browser message format."""
import os
import ast
import importlib.util
from pathlib import Path
import sys
import types

from adapter import digest, local, pin, read_file, require, strict_json
from pins import verify_release

SCHEMA = 'mesh-scout-forge-operator-host/v1'
RECEIVER_LF_PINS = {
    'maya_convert.py':'37fa01db08de3acc34572f1a1f8765286a7087401488d29b13ccf81568817cb3',
    'mesh_scout_clean_blender.py':'d5f1199540fe55e976705980da39d1eb9103c2d49ff2ea034096548b9b9e6099',
    'mesh_scout_clean_maya.py':'84fff3b2b3dab78653c2d2699bb28e74c73e4b347694a70ee9d72afa5593873e',
    'mesh_scout_clean_topology.py':'a6ecc5e45cc62be7e58d9c709c992247d29fc6f3678fb9eb3e41f5e02f049e59',
    'mesh_scout_maya.py':'300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c',
    'mesh_scout_receiver.py':'1b9be5f3ba9490ed54bd5b670e4e53967bdce4293b79c1c93b1a558e5064cbda',
    'mesh_scout_recovery.py':'200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809',
}
# Whole approved cohorts, not per-file mix-and-match or hashes of an unknown live
# installation. IMAGE16 source/readback 9ecdb5c71a3c08e103f9c9c1010d6c4f867bf8a5
# plus the accepted three 789e0b21095fddb14cc230ac1fb5ceb370b588c6 handlers.
RECEIVER_COHORTS = {
    'P03_BASE_05b11':RECEIVER_LF_PINS,
    'P03_3_IMAGE16_AND_789e0b':dict(RECEIVER_LF_PINS,**{
        'mesh_scout_receiver.py':'752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7',
        'mesh_scout_recovery.py':'87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1',
        'mesh_scout_clean_blender.py':'ec6de50fce563586b90f7938cc5947babe3f155b797974fab17b9195db8b6445',
        'mesh_scout_clean_maya.py':'70c83379eb417c5cbb421fcd78e33e6b0bd470f460dd34914fbc4b1adc6fb69d',
        'mesh_scout_clean_topology.py':'cd9d1d02c4dcd78c6050e22a84ede5e7c67a184b8c8a7752538b1c3f30f97f18',
    }),
}
RUNTIME_FILES = {
    'adapter.py','server.py','runner.py','worker.py','summary.py','pins.py','process_tree.py',
    'ui/__init__.py','ui/controller.py','ui/maya_panel.py',
    'operator_host/__init__.py','operator_host/config.py','operator_host/bootstrap.py','operator_host/prepare.py',
}
FIELDS = {'schema','mode','profile_root','scripts_root','import_root','runtime_root','runtime_code',
          'receiver_code','receiver_cohort','pair_path','pair_sha256','extension_origin','receiver_port','forge_port',
          'release_root','forge_config','forge_config_sha256','output_root','jobs_root',
          'python','python_sha256','mayapy','mayapy_sha256','maya_exe','maya_exe_sha256','blender','blender_sha256','dependencies'}


def load(path, expected_sha):
    raw = read_file(local(path), 65536)
    require(digest(raw) == pin(expected_sha), 'HOLD_OPERATOR_CONFIG_PIN')
    cfg = strict_json(raw)
    require(isinstance(cfg, dict) and set(cfg) == FIELDS and cfg['schema'] == SCHEMA
            and cfg['mode'] == 'PRIMARY_PROFILE', 'HOLD_OPERATOR_CONFIG')
    require(type(cfg['receiver_port']) is int and cfg['receiver_port'] == 17556
            and type(cfg['forge_port']) is int and cfg['forge_port'] == 17557, 'HOLD_OPERATOR_PORT')
    for field in ['profile_root','scripts_root','import_root','runtime_root','release_root','forge_config','output_root',
                  'jobs_root','python','mayapy','maya_exe','blender','dependencies','pair_path']:
        require(isinstance(cfg[field], str) and Path(cfg[field]).is_absolute(), 'HOLD_OPERATOR_PATH')
        local(cfg[field])
    import re
    require(isinstance(cfg['extension_origin'],str) and re.fullmatch('chrome-extension://[a-p]{32}',cfg['extension_origin']), 'HOLD_OPERATOR_ORIGIN')
    require(isinstance(cfg['runtime_code'], dict) and set(cfg['runtime_code']) == RUNTIME_FILES
            and isinstance(cfg['receiver_code'], dict) and set(cfg['receiver_code']) == set(RECEIVER_LF_PINS)
            and cfg['receiver_cohort'] in RECEIVER_COHORTS, 'HOLD_OPERATOR_CODE_COHORT')
    for name in ['pair_sha256','forge_config_sha256','python_sha256','mayapy_sha256','maya_exe_sha256','blender_sha256']:
        pin(cfg[name])
    for table in ('runtime_code','receiver_code'):
        for value in cfg[table].values():pin(value)
    profile, scripts, originals = map(Path, (cfg['profile_root'],cfg['scripts_root'],cfg['import_root']))
    output, jobs, runtime, release = map(Path,(cfg['output_root'],cfg['jobs_root'],cfg['runtime_root'],cfg['release_root']))
    require(scripts.is_relative_to(profile) and scripts != profile, 'HOLD_OPERATOR_PROFILE')
    require(jobs.is_relative_to(output) and jobs != output, 'HOLD_OPERATOR_JOBS')
    for source in (profile, originals, runtime, release, Path(cfg['dependencies'])):
        require(not output.is_relative_to(source) and not source.is_relative_to(output), 'HOLD_OPERATOR_ROOT_OVERLAP')
    require(not originals.is_relative_to(runtime) and not runtime.is_relative_to(originals), 'HOLD_OPERATOR_ROOT_OVERLAP')
    return cfg


def verify_files(cfg):
    runtime = local(cfg['runtime_root'])
    actual = {p.relative_to(runtime).as_posix() for p in runtime.rglob('*') if p.is_file() and p.suffix in ('.py','.pyc','.pyd')}
    require(actual == RUNTIME_FILES, 'HOLD_OPERATOR_RUNTIME_INVENTORY')
    for name, expected in cfg['runtime_code'].items():
        require(digest(read_file(runtime/name, 4*1024*1024)) == expected, 'HOLD_OPERATOR_RUNTIME_PIN')
    observed={}
    for name, expected in cfg['receiver_code'].items():
        raw = read_file(Path(cfg['scripts_root'])/name,4*1024*1024)
        observed[name]=digest(raw.replace(b'\r\n',b'\n'))
        require(digest(raw) == expected, 'HOLD_OPERATOR_P03_PIN')
        module = sys.modules.get(name[:-3])
        if module is not None:
            require(local(module.__file__) == Path(cfg['scripts_root'])/name, 'HOLD_OPERATOR_P03_MODULE')
    require(observed == RECEIVER_COHORTS[cfg['receiver_cohort']], 'HOLD_OPERATOR_P03_PROVENANCE')
    for name in ['python','mayapy','maya_exe','blender']:
        require(digest(read_file(cfg[name],256*1024*1024)) == cfg[name+'_sha256'], 'HOLD_OPERATOR_EXECUTABLE_PIN')
    require(Path(cfg['mayapy']).name.lower()=='mayapy.exe' and Path(cfg['maya_exe']).name.lower()=='maya.exe'
            and Path(cfg['blender']).name.lower()=='blender.exe'
            and Path(cfg['maya_exe']) == Path(cfg['mayapy']).with_name('maya.exe'), 'HOLD_OPERATOR_EXECUTABLE')
    pair_raw = read_file(cfg['pair_path'],4096)
    require(digest(pair_raw) == cfg['pair_sha256'], 'HOLD_OPERATOR_PAIR_PIN')
    pair = strict_json(pair_raw)
    require(isinstance(pair,dict) and pair.get('origin') == cfg['extension_origin'] and isinstance(pair.get('token'),str), 'HOLD_OPERATOR_PAIR')
    raw = read_file(cfg['forge_config'],131072)
    require(digest(raw)==cfg['forge_config_sha256'], 'HOLD_OPERATOR_FORGE_CONFIG')
    host = strict_json(raw)
    expected = {key:cfg[key] for key in ['mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','dependencies']}
    expected.update(jobs=cfg['jobs_root'],mesh_scout=str(Path(cfg['release_root'])/'mesh-scout'))
    require(host == expected, 'HOLD_OPERATOR_FORGE_CONFIG')
    verify_release(cfg['release_root'])
    return pair


def verify_module_code(module,raw,path,name):
    """Check expected symbols, not an attacker-controlled list of actual functions."""
    path=Path(path)
    require(local(module.__file__)==path,'HOLD_OPERATOR_LOADED_CODE')
    compiled=compile(raw,str(path),'exec',dont_inherit=True,optimize=0)
    namespace=vars(module)
    def check_fn(fn,expected):
        if isinstance(fn,(staticmethod,classmethod)):fn=fn.__func__
        require(isinstance(fn,types.FunctionType) and fn.__globals__ is namespace
                and fn.__code__==expected and fn.__code__.co_linetable==expected.co_linetable
                and os.path.samefile(fn.__code__.co_filename,path),'HOLD_OPERATOR_LOADED_CODE')
    for expected in compiled.co_consts:
        if not isinstance(expected,types.CodeType) or expected.co_name.startswith('<'):continue
        value=namespace.get(expected.co_name)
        if expected.co_flags & 2:check_fn(value,expected)  # CO_NEWLOCALS: function, not class body.
        else:
            require(isinstance(value,type) and value.__module__==name,'HOLD_OPERATOR_LOADED_CODE')
            for method in expected.co_consts:
                if isinstance(method,types.CodeType) and not method.co_name.startswith('<'):
                    check_fn(vars(value).get(method.co_name),method)
    local_modules={rel[:-3].replace('/','.') for rel in RUNTIME_FILES}
    local_modules={key[:-9] if key.endswith('.__init__') else key for key in local_modules}
    package=name if hasattr(module,'__path__') else name.rpartition('.')[0]
    for node in ast.parse(raw).body:
        if not isinstance(node,ast.ImportFrom):continue
        target=importlib.util.resolve_name('.'*node.level+(node.module or ''),package) if node.level else node.module
        if target not in local_modules:continue
        for item in node.names:
            bound=item.asname or item.name
            if node.module is None:
                wanted=sys.modules.get(target+'.'+item.name)
            else:
                owner=sys.modules.get(target);wanted=getattr(owner,item.name,None) if owner else None
            require(wanted is not None and namespace.get(bound) is wanted,'HOLD_OPERATOR_LOADED_ALIAS')


def verify_loaded_runtime(cfg):
    """Reject cached/shadowed or monkeypatched P04 code and local imported aliases."""
    root=Path(cfg['runtime_root'])
    for relative in RUNTIME_FILES:
        name=relative[:-3].replace('/','.')
        if name.endswith('.__init__'):name=name[:-9]
        module=sys.modules.get(name)
        if module is not None:verify_module_code(module,read_file(root/relative,4*1024*1024),root/relative,name)
