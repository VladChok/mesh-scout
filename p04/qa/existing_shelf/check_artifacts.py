"""Offline compatibility check. Text and PNG reads only; does not import Maya."""
import ast
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

def main(bundle, shelf, launcher):
    d=runpy.run_path(str(bundle/'Repair_MeshScout_FORGE.py'))
    sha=d['sha']; data=shelf.read_bytes(); code=launcher.read_bytes()
    assert sha(data)==d['SHELF_PIN'] and sha(code)==d['ENTRY_PIN']
    blocks=d['split_native'](data)
    assert len(blocks)==3
    new=d['fixed'](data,bundle); assert d['recognized_native'](new,data,bundle)
    pins={}; commands={}
    def cb(block):
        return json.loads(re.search(r'(?m)^        -command (".*") *$',block)[1])
    for i,(label,(fn,name,pin,_)) in enumerate(d['BUTTONS'].items(),1):
        assert sha((bundle/name).read_bytes())==pin
        a,b=cb(blocks[i]),cb(d['split_native'](new)[i])
        assert a==b==d['action'](launcher,d['ENTRY_PIN'],fn)
        assert isinstance(ast.parse(a),ast.Module)
        commands[label]=sha(a.encode());pins[name]=pin
    # Executable flags or substituted icons must not be mistaken for a native round trip.
    for bad in [new+b"\nprint 1;",new.replace(b"-flat 1",b"-flat 0",1),
                new.replace(b"forge-label.png",b"alien-label.png",1),
                new.replace(b"scope['show']",b"scope['open']",1)]:
        assert bad!=new and not d['recognized_native'](bad,data,bundle)
    return dict(shelf_sha=sha(data),shelf_bytes=len(data),entry_sha=sha(code),
        prepared_file_sha=sha(new),repair_sha=sha((bundle/'Repair_MeshScout_FORGE.py').read_bytes()),
        image_sha=pins,unchanged_commands_sha=commands,primary_writes=0,
        unknown_commands_and_image_substitutions_refused=True)

if __name__=='__main__':
    print(json.dumps(main(*(Path(a).absolute() for a in sys.argv[1:])),indent=2))
