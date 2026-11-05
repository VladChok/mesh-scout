"""Windows file DACL primitives for bounded P01 recovery and scratch regression.

No privilege enabling, owner/group setter, SACL setter, recursion or Chrome API.
Raw security snapshots are private data; callers export only redacted summaries.
"""
import base64,ctypes,hashlib,os
from pathlib import Path
from ctypes import wintypes as W

NAMES=('popup.html','popup.css','popup.js','direct-popup.js')
class GuardError(RuntimeError): pass
if os.name=='nt':
    adv=ctypes.WinDLL('advapi32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    adv.GetNamedSecurityInfoW.argtypes=[W.LPWSTR,W.DWORD,W.DWORD,*([ctypes.POINTER(ctypes.c_void_p)]*5)]
    adv.GetNamedSecurityInfoW.restype=W.DWORD
    adv.SetNamedSecurityInfoW.argtypes=[W.LPWSTR,W.DWORD,W.DWORD,*([ctypes.c_void_p]*4)]
    adv.SetNamedSecurityInfoW.restype=W.DWORD
    adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes=[ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.POINTER(W.LPWSTR),ctypes.POINTER(W.DWORD)]
    adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes=[W.LPCWSTR,W.DWORD,ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(W.DWORD)]
    adv.GetSecurityDescriptorControl.argtypes=[ctypes.c_void_p,ctypes.POINTER(W.WORD),ctypes.POINTER(W.DWORD)]
    adv.GetSecurityDescriptorDacl.argtypes=[ctypes.c_void_p,ctypes.POINTER(W.BOOL),ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(W.BOOL)]
    adv.GetSecurityDescriptorLength.argtypes=[ctypes.c_void_p];adv.GetSecurityDescriptorLength.restype=W.DWORD
    adv.GetAce.argtypes=[ctypes.c_void_p,W.DWORD,ctypes.POINTER(ctypes.c_void_p)]
    adv.ConvertSidToStringSidW.argtypes=[ctypes.c_void_p,ctypes.POINTER(W.LPWSTR)]
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def _sid(pointer):
    if not pointer: return None
    text=W.LPWSTR()
    if not adv.ConvertSidToStringSidW(pointer,ctypes.byref(text)): raise ctypes.WinError(ctypes.get_last_error())
    try:return text.value
    finally:kernel.LocalFree(text)
def _sddl(pointer,info):
    text=W.LPWSTR();length=W.DWORD()
    if not adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(pointer,1,info,ctypes.byref(text),ctypes.byref(length)): raise ctypes.WinError(ctypes.get_last_error())
    try:return text.value
    finally:kernel.LocalFree(text)
def snapshot(path,sacl=True):
    path=Path(path);owner=ctypes.c_void_p();group=ctypes.c_void_p();dacl=ctypes.c_void_p();sd=ctypes.c_void_p()
    result=adv.GetNamedSecurityInfoW(str(path),1,7,ctypes.byref(owner),ctypes.byref(group),ctypes.byref(dacl),None,ctypes.byref(sd))
    if result: raise OSError(result,'GET_SECURITY_FAILED')
    try:
        control=W.WORD();revision=W.DWORD()
        if not adv.GetSecurityDescriptorControl(sd,ctypes.byref(control),ctypes.byref(revision)):raise ctypes.WinError(ctypes.get_last_error())
        if not dacl:raise GuardError('NULL_DACL')
        count=ctypes.c_uint16.from_address(dacl.value+4).value;aces=[]
        for index in range(count):
            ace=ctypes.c_void_p()
            if not adv.GetAce(dacl,index,ctypes.byref(ace)): raise ctypes.WinError(ctypes.get_last_error())
            kind=ctypes.c_ubyte.from_address(ace.value).value;flags=ctypes.c_ubyte.from_address(ace.value+1).value
            if kind not in (0,1):raise GuardError('UNSUPPORTED_ACE_TYPE')
            mask=ctypes.c_uint32.from_address(ace.value+4).value
            aces.append({'type':kind,'flags':flags,'mask':mask,'sid':_sid(ace.value+8)})
        data={'owner':_sid(owner),'group':_sid(group),'control':control.value,'sddl':_sddl(sd,7),'aces':aces,'protected':bool(control.value&0x1000)}
    finally:kernel.LocalFree(sd)
    stat=path.stat()
    if getattr(stat,'st_file_attributes',0)&0x400:raise GuardError('REPARSE_PATH')
    data['metadata']={'size':stat.st_size,'mtime_ns':stat.st_mtime_ns,'birthtime_ns':getattr(stat,'st_birthtime_ns',None),'attributes':getattr(stat,'st_file_attributes',None)}
    if path.is_file():data['sha256']=sha(path)
    if sacl:
        audit=ctypes.c_void_p()
        code=adv.GetNamedSecurityInfoW(str(path),1,8,None,None,None,None,ctypes.byref(audit))
        data['sacl_readable']=code==0;data['sacl_read_error']=int(code)
        if not code:
            try:data['sacl_sddl']=_sddl(audit,8)
            finally:kernel.LocalFree(audit)
    return data
def semantic(data):return [(a['type'],a['flags'],a['mask'],a['sid']) for a in data['aces']]
def prove_target(parent,siblings):
    if len(siblings)<3:raise GuardError('NEED_THREE_SIBLINGS')
    first=siblings[0]
    if first['protected'] or not first['aces'] or any(not a['flags']&16 for a in first['aces']):raise GuardError('EXPLICIT_OR_PROTECTED_SIBLING')
    for item in siblings:
        if semantic(item)!=semantic(first) or item['owner']!=first['owner'] or item['group']!=first['group'] or item['protected']!=first['protected']:raise GuardError('ACL_TARGET_AMBIGUOUS')
    expected=[]
    for ace in parent['aces']:
        if not ace['flags']&1:continue
        sid={'S-1-3-0':first['owner'],'S-1-3-1':first['group']}.get(ace['sid'],ace['sid'])
        expected.append((ace['type'],16,ace['mask'],sid))
    if expected!=semantic(first):raise GuardError('PARENT_SIBLING_INHERITANCE_DISAGREEMENT')
    if any(a['type']!=0 for a in first['aces']):raise GuardError('DENY_ACL_REQUIRES_REVIEW')
    return first
def _set_dacl(path,sddl,protected):
    """SetNamedSecurityInfo gets DACL flags only; owner/group/SACL pointers NULL."""
    sd=ctypes.c_void_p();size=W.DWORD()
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl,1,ctypes.byref(sd),ctypes.byref(size)):raise ctypes.WinError(ctypes.get_last_error())
    try:
        present=W.BOOL();defaulted=W.BOOL();acl=ctypes.c_void_p()
        if not adv.GetSecurityDescriptorDacl(sd,ctypes.byref(present),ctypes.byref(acl),ctypes.byref(defaulted)):raise ctypes.WinError(ctypes.get_last_error())
        if not present.value or not acl:raise GuardError('NULL_DACL_TARGET')
        info=4|(0x80000000 if protected else 0x20000000)
        code=adv.SetNamedSecurityInfoW(str(path),1,info,None,None,acl,None)
        if code:raise OSError(code,'DACL_SET_FAILED')
    finally:kernel.LocalFree(sd)
def repair_one(path,before,target):
    now=snapshot(path)
    if now!=before:raise GuardError('FOREIGN_CONTENT_OR_SECURITY_EDIT')
    if before['owner']!=target['owner'] or before['group']!=target['group']:raise GuardError('OWNER_GROUP_AMBIGUOUS')
    _set_dacl(path,target['sddl'],False)
    after=snapshot(path)
    if after.get('sha256')!=before.get('sha256') or after['metadata']!=before['metadata']:raise GuardError('CONTENT_OR_FILE_METADATA_CHANGED')
    if after['owner']!=before['owner'] or after['group']!=before['group']:raise GuardError('OWNER_GROUP_CHANGED')
    if semantic(after)!=semantic(target) or after['protected']!=target['protected']:raise GuardError('DACL_POSTCHECK_FAILED')
    # Only DACL control bits may differ. No owner/group/audit setter is called.
    dacl_bits=0x4|0x8|0x100|0x400|0x1000
    if (after['control']&~dacl_bits)!=(before['control']&~dacl_bits):raise GuardError('NON_DACL_CONTROL_CHANGED')
    if before.get('sacl_readable') and after.get('sacl_readable') and after['sacl_sddl']!=before['sacl_sddl']:raise GuardError('SACL_CHANGED')
    return after
def restrict_private_directory(path,owner):
    _set_dacl(path,'D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;'+owner+')',True)
def replace_file(target,stage):
    function=kernel.ReplaceFileW
    function.argtypes=[W.LPCWSTR,W.LPCWSTR,W.LPCWSTR,W.DWORD,ctypes.c_void_p,ctypes.c_void_p];function.restype=W.BOOL
    if not function(str(target),str(stage),None,0,None,None):raise ctypes.WinError(ctypes.get_last_error())
def scratch_case(root,template=None):
    """Reproduce restricted-stage incident, DACL-only repair and safe staging."""
    root=Path(root);root.mkdir();normal=root/'normal';normal.mkdir();private=root/'private';private.mkdir()
    # The test may itself live under a restricted backup. Make the analogous
    # normal parent explicit, rather than accidentally giving both sides 2 ACEs.
    template_supplied=template is not None
    if template is None:
        baseline=root/'baseline';baseline.write_bytes(b'owned baseline');template=snapshot(baseline)
    entries=[dict(a) for a in template['aces']]
    if not template_supplied and not any(a['sid']=='S-1-5-32-545' for a in entries):
        entries.append({'type':0,'mask':0x1200a9,'sid':'S-1-5-32-545'})
    if any(a['type']!=0 for a in entries):raise GuardError('SCRATCH_TEMPLATE_DENY')
    normal_sddl='D:P'+''.join('(A;OICI;0x%x;;;%s)'%(a['mask'],a['sid']) for a in entries)
    _set_dacl(normal,normal_sddl,True)
    siblings=[]
    for n in ['manifest.json','background.js','direct-bridge.js']:
        file=normal/n;file.write_bytes(b'unchanged sibling');siblings.append(snapshot(file))
    parent=snapshot(normal);target=prove_target(parent,siblings)
    template_exact=not template_supplied or semantic(target)==semantic(template)
    if not template_exact:raise GuardError('SCRATCH_CHANGED_PROVIDED_TEMPLATE')
    restrict_private_directory(private,target['owner'])
    destination=normal/'popup.html';destination.write_bytes(b'old UI')
    before=snapshot(destination);persist=root/'captured-before.json'
    import json
    persist.write_text(json.dumps(before),'utf-8')
    stage=private/'candidate';stage.write_bytes(b'candidate UI');replace_file(destination,stage)
    bad=snapshot(destination)
    if semantic(bad)==semantic(target):raise GuardError('INCIDENT_NOT_REPRODUCED')
    fixed=repair_one(destination,bad,target)
    # Foreign edit blocks a mutation, leaving file/DACL exactly as found.
    destination.write_bytes(b'foreign edit');foreign=snapshot(destination)
    blocked=False
    try:repair_one(destination,fixed,target)
    except GuardError:blocked=True
    if not blocked or snapshot(destination)!=foreign:raise GuardError('FOREIGN_EDIT_GUARD_FAILED')
    # Safer future content stage: create beside destination, capture BEFORE write.
    same_parent=normal/'owned-stage';same_parent.write_bytes(b'next UI')
    captured=snapshot(destination);(root/'before-safe-replace.json').write_text(json.dumps(captured),'utf-8')
    if semantic(snapshot(same_parent))!=semantic(target):raise GuardError('SAFE_STAGE_ACL_MISMATCH')
    replace_file(destination,same_parent)
    after=snapshot(destination)
    if semantic(after)!=semantic(target) or after['owner']!=captured['owner'] or after['group']!=captured['group']:raise GuardError('SAFE_REPLACE_SECURITY_CHANGED')
    if sha(destination)!=hashlib.sha256(b'next UI').hexdigest():raise GuardError('SAFE_REPLACE_BYTES_CHANGED')
    # A known partial completion must stop at a subsequent foreign edit, never
    # overwrite that file or silently roll back earlier verified work.
    partial=[]
    for index in range(2):
        path=normal/('partial-'+str(index));path.write_bytes(b'partial candidate')
        _set_dacl(path,snapshot(private)['sddl'],True)
        partial.append((path,snapshot(path)))
    first=repair_one(*partial[0],target)
    partial[1][0].write_bytes(b'foreign second file');second=snapshot(partial[1][0]);partial_blocked=False
    try:repair_one(*partial[1],target)
    except GuardError:partial_blocked=True
    if not partial_blocked or snapshot(partial[1][0])!=second or snapshot(partial[0][0])!=first:raise GuardError('PARTIAL_FAILURE_GUARD_FAILED')
    return {'restricted_stage_regression':'REPRODUCED','private_capture_before_write':persist.exists(),'DACL_only_repair':'PASS','foreign_edit_guard':'PASS','partial_failure_guard':'PASS','safe_same_parent_stage':'PASS','provided_template_exact_match':template_exact,'owner_group_file_metadata_preserved':True,'SACL_equality':'PASS' if bad.get('sacl_readable') and fixed.get('sacl_readable') else 'UNVERIFIED_NO_PRIVILEGE_REQUEST','security_information_mask':'DACL_ONLY|UNPROTECTED_DACL','sibling_content_unchanged':all(sha(normal/n)==hashlib.sha256(b'unchanged sibling').hexdigest() for n in ['manifest.json','background.js','direct-bridge.js'])}
