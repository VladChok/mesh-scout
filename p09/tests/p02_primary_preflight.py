"""P02 prepare only. Installed files are read-only; all mutations are scratch.

No apply, Chrome, registry, receiver, Maya, privilege-enabling or install entry.
"""
import argparse,base64,ctypes,datetime,hashlib,json,os,stat,subprocess,uuid
from pathlib import Path
import p01_windows_acl as acl

REPO=Path(__file__).resolve().parents[2]
PIN='c918222343d44be03e2c769b8c227a753e334aea'
NAMES=('background.js','direct-bridge.js','direct-popup.js')
ID='phnlbpccdjaoiekeaideeabkmfjpmlmi'
WORKSPACE=REPO.parents[1]

def require(value,message):
    if not value:raise acl.GuardError(message)

def write(path,value):
    with Path(path).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(value,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())

def read(path):return json.loads(Path(path).read_text('utf-8-sig'))
def digest(raw):return hashlib.sha256(raw).hexdigest()
def git(*args):return subprocess.check_output(['git',*args],cwd=REPO)

def no_reparse(path):
    path=Path(path).absolute()
    for p in [path,*path.parents]:
        require(not p.is_symlink() and not getattr(p.stat(),'st_file_attributes',0)&0x400,'REPARSE_PATH')
    return path

def destination_path(path):
    raw=Path(path);require('..' not in raw.parts,'PARENT_TRAVERSAL')
    absolute=raw.absolute();ancestor=absolute.parent
    while not ancestor.exists():ancestor=ancestor.parent
    no_reparse(ancestor)
    return absolute.resolve(strict=False)

def file_times(path,restore=None):
    """Exact Win32 creation/last-write ticks, including Python3.11 fallback."""
    k=acl.kernel
    k.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
    k.CreateFileW.restype=ctypes.c_void_p
    k.CloseHandle.argtypes=[ctypes.c_void_p]
    k.GetFileTime.argtypes=[ctypes.c_void_p,*([ctypes.c_void_p]*3)]
    k.SetFileTime.argtypes=[ctypes.c_void_p,*([ctypes.c_void_p]*3)]
    handle=k.CreateFileW(str(path),0x100 if restore else 0x80,7,None,3,0,None)
    require(handle not in (None,ctypes.c_void_p(-1).value),'FILE_ATTRIBUTES_HANDLE')
    created,written=ctypes.c_uint64(),ctypes.c_uint64()
    try:
        if restore:
            created.value=restore['creation'];written.value=restore['write']
            require(k.SetFileTime(handle,ctypes.byref(created),None,ctypes.byref(written)),'SET_FILE_TIME')
        require(k.GetFileTime(handle,ctypes.byref(created),None,ctypes.byref(written)),'GET_FILE_TIME')
        return {'creation':created.value,'write':written.value}
    finally:k.CloseHandle(handle)

def snap(path):
    value=acl.snapshot(path)
    if Path(path).is_file():value['file_times']=file_times(path)
    return value

def same_security(a,b):
    return all(a[k]==b[k] for k in ['owner','group','sddl','control','protected','aces'])

def inventory(root):
    no_reparse(root);result={}
    for p in sorted(root.rglob('*')):
        no_reparse(p)
        if p.is_file():
            require(stat.S_ISREG(p.stat().st_mode),'NOT_REGULAR_FILE')
            result[p.relative_to(root).as_posix()]=snap(p)
    return result

def bytes_copy(raw,path):
    with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def scratch_roundtrip(work,originals,candidate,baseline_bytes):
    """Always refuses installed destinations. All target roots must be new."""
    work=destination_path(work);require(not work.exists(),'SCRATCH_EXISTS')
    require(any(work.is_relative_to(WORKSPACE/'work'/n) for n in ['p02-primary-preflight','p02-primary-preflight-review']),'SCRATCH_SCOPE')
    installed=Path(os.environ['LOCALAPPDATA'])/'MeshScout/extension'
    require(not work.is_relative_to(installed.absolute()),'INSTALLED_MUTATION_FORBIDDEN')
    no_reparse(work.parent);work.mkdir()
    normal=work/'normal';normal.mkdir()
    template=originals[NAMES[0]]
    require(all(same_security(v,template) for v in originals.values()),'PER_FILE_ACL_NOT_EQUIVALENT')
    require(not template['protected'] and all(a['type']==0 and a['flags']==16 for a in template['aces']),'UNSUPPORTED_TARGET_ACL')
    acl._set_dacl(normal,'D:P'+''.join('(A;OICI;0x%x;;;%s)'%(a['mask'],a['sid']) for a in template['aces']),True)
    protected=work/'private';protected.mkdir();acl.restrict_private_directory(protected,template['owner'])
    require(set(originals)==set(candidate)==set(baseline_bytes)==set(NAMES),'EXACT_THREE_FILE_SCOPE')
    baseline={}
    for n in NAMES:
        require(digest(baseline_bytes[n])==originals[n]['sha256'],'BASELINE_BYTES_NOT_BACKUP')
        bytes_copy(baseline_bytes[n],normal/n)
        file_times(normal/n,originals[n]['file_times'])
        acl.kernel.SetFileAttributesW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32]
        require(acl.kernel.SetFileAttributesW(str(normal/n),originals[n]['metadata']['attributes']),'CLONE_ATTRIBUTES')
        baseline[n]=snap(normal/n)
        require(baseline[n]==originals[n],'ORIGINAL_PER_FILE_METADATA_NOT_REPRODUCED')
    untouched=normal/'protected-neighbor';bytes_copy(b'unchanged',untouched);neighbor=snap(untouched)
    journal=[];parent_before=snap(normal)
    def guard(expected):
        require(same_security(snap(normal),parent_before),'PARENT_SECURITY_CHANGED')
        require({p.name for p in normal.iterdir()}==set(NAMES)|{'protected-neighbor'},'COHORT_CHANGED')
        require(snap(untouched)==neighbor,'NEIGHBOR_CHANGED')
        for n,s in expected.items():require(snap(normal/n)==s,'FOREIGN_CONTENT_OR_SECURITY_EDIT')
    def replace(n,raw,before,restore=False,inject_after_os_success=False):
        require(snap(normal/n)==before,'FOREIGN_CONTENT_OR_SECURITY_EDIT')
        stage=normal/('.p02-'+uuid.uuid4().hex)
        bytes_copy(raw,stage)
        require(stage.parent== (normal/n).parent and stage.stat().st_dev==(normal/n).stat().st_dev,'STAGE_LOCATION')
        require(same_security(snap(stage),before),'STAGE_ACL_DIFFERS')
        require(snap(normal/n)==before,'FOREIGN_EDIT_BEFORE_REPLACE')
        journal.append({'file':n,'phase':'INTENT','before':before['sha256'],'candidate':digest(raw)})
        acl.replace_file(normal/n,stage)
        if inject_after_os_success:raise OSError('INJECTED_AFTER_OS_SUCCESS')
        if restore:
            file_times(normal/n,baseline[n]['file_times'])
            acl.kernel.SetFileAttributesW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32]
            require(acl.kernel.SetFileAttributesW(str(normal/n),baseline[n]['metadata']['attributes']),'RESTORE_ATTRIBUTES')
        after=snap(normal/n)
        require(after['sha256']==digest(raw) and same_security(after,before),'POST_REPLACE_SHA_SECURITY')
        if restore:require(after==baseline[n],'ROLLBACK_METADATA_MISMATCH')
        journal[-1]['phase']='VERIFIED';return after
    saved={n:(normal/n).read_bytes() for n in NAMES}
    current=dict(baseline);guard(current)
    for n in NAMES:current[n]=replace(n,candidate[n],current[n]);guard(current)
    for n in reversed(NAMES):current[n]=replace(n,saved[n],current[n],True);guard(current)
    require(current==baseline,'ROUNDTRIP_NOT_EXACT')
    # Foreign bytes/security and full-cohort edits must be rejected unchanged.
    def rejected(action):
        try:action()
        except acl.GuardError:return True
        raise AssertionError('MISSING_GUARD')
    n=NAMES[0];(normal/n).write_bytes(b'FOREIGN');foreign=snap(normal/n)
    rejected(lambda:guard(baseline));require(snap(normal/n)==foreign,'FOREIGN_BYTES_OVERWRITTEN')
    (normal/n).write_bytes(saved[n]);file_times(normal/n,baseline[n]['file_times']);require(snap(normal/n)==baseline[n],'BASELINE_RESET_FAILED')
    acl._set_dacl(normal/n,snap(protected)['sddl'],True);foreign=snap(normal/n)
    rejected(lambda:guard(baseline));require(snap(normal/n)==foreign,'FOREIGN_ACL_OVERWRITTEN')
    acl._set_dacl(normal/n,baseline[n]['sddl'],baseline[n]['protected']);require(snap(normal/n)==baseline[n],'ACL_RESET_FAILED')
    extra=normal/'foreign-extra';bytes_copy(b'foreign',extra);rejected(lambda:guard(baseline));extra.unlink()
    acl._set_dacl(normal,snap(protected)['sddl'],True);foreign_parent=snap(normal)
    rejected(lambda:guard(baseline));require(same_security(snap(normal),foreign_parent),'FOREIGN_PARENT_CHANGED')
    acl._set_dacl(normal,parent_before['sddl'],parent_before['protected']);guard(baseline)
    # A partial/uncertain write stops. No automatic rollback or replay.
    current=dict(baseline);current[NAMES[0]]=replace(NAMES[0],candidate[NAMES[0]],current[NAMES[0]])
    (normal/NAMES[1]).write_bytes(b'FOREIGN_SECOND');foreign=snap(normal/NAMES[1]);first=snap(normal/NAMES[0])
    rejected(lambda:guard(current));require(snap(normal/NAMES[0])==first and snap(normal/NAMES[1])==foreign,'PARTIAL_AUTO_RETRY')
    # Guard a bad backup before using its bytes, independently of destination.
    backup=protected/'restore-byte';bytes_copy(saved[n],backup);expected=digest(saved[n]);backup.write_bytes(b'TAMPERED')
    rejected(lambda:require(acl.sha(backup)==expected,'BACKUP_SHA_CHANGED'));backup.unlink()
    rejected(lambda:require(backup.exists(),'BACKUP_MISSING'))
    old=normal/NAMES[2];before=snap(old)
    try:replace(NAMES[2],candidate[NAMES[2]],before,inject_after_os_success=True)
    except OSError as error:require(str(error)=='INJECTED_AFTER_OS_SUCCESS','UNEXPECTED_OS_FAILURE')
    else:raise AssertionError('INJECTION_NOT_EXECUTED')
    observed=snap(old);require(observed['sha256']==digest(candidate[NAMES[2]]) and snap(normal/NAMES[0])==first,'UNCERTAIN_OUTCOME_CHANGED_OTHER_FILE')
    require(journal[-1]['phase']=='INTENT','UNCERTAIN_MARKED_VERIFIED')
    write(work/'journal.private.json',journal)
    # Historical restricted staging regression, entirely under scratch.
    regression=acl.scratch_case(work/'restricted-stage-regression',template)
    return {'roundtrip_original_bytes_SDDL_owner_group_control_creation_mtime_attributes':'PASS',
      'same_parent_same_volume_stage':'PASS','foreign_bytes_guard':'PASS','foreign_security_guard':'PASS',
      'foreign_parent_security_guard':'PASS','baseline_uses_actual_backup_bytes_and_original_metadata':True,
      'cohort_guard':'PASS','tampered_missing_backup_guard':'PASS','partial_stop_no_auto_rollback':'PASS',
      'uncertain_OS_success_observed_no_auto_retry':'PASS','old_neighbor_unchanged':snap(untouched)==neighbor,
      'restricted_stage_regression':regression,'production_apply_entrypoint':'ABSENT','journal_entries':len(journal)}

def prepare(work,out):
    work,out=destination_path(work),destination_path(out)
    # Containment guards precede every directory/file/security mutation.
    allowed=WORKSPACE/'work/p02-primary-preflight'
    require(work.is_relative_to(allowed/'private') and out.is_relative_to(allowed/'public'),'PREPARE_WORKSPACE_SCOPE')
    require(not work.is_relative_to(out) and not out.is_relative_to(work),'OVERLAPPING_OUTPUTS')
    for destination in [work,out]:
        ancestor=destination.parent
        while not ancestor.exists():ancestor=ancestor.parent
        no_reparse(ancestor)
    require(not work.exists() and not out.exists(),'NEW_DIRECTORY_REQUIRED')
    work.mkdir(parents=True);acl.restrict_private_directory(work,acl.snapshot(work)['owner'])
    out.mkdir(parents=True)
    root=no_reparse(Path(os.environ['LOCALAPPDATA'])/'MeshScout/extension')
    require(root.stat().st_dev==work.stat().st_dev,'SCRATCH_NOT_ON_INSTALLED_VOLUME')
    before=inventory(root);require(len(before)==28,'INSTALLED_COHORT_NOT_28')
    historic=read(REPO/'p09/P09_POPUP_P01_PRIMARY_UI_EVIDENCE/protected-24-sha256.json')
    expected={n:v['after'] for n,v in historic.items()}
    expected.update({v['file']:v['after'] for v in read(REPO/'p09/P09_POPUP_P01_PRIMARY_UI_EVIDENCE/four-file-sha256.json')})
    require({n:v['sha256'] for n,v in before.items()}==expected,'INSTALLED_BASELINE_CHANGED')
    manifest=read(root/'manifest.json');key=hashlib.sha256(base64.b64decode(manifest['key'])).hexdigest()[:32]
    require(''.join(chr(97+int(c,16)) for c in key)==ID,'EXTENSION_ID_CHANGED')
    parent=snap(root);acl.prove_target(parent,[v for n,v in before.items() if n not in NAMES])
    runtime={v['path']:v['sha256'] for v in read(REPO/'p09/P02_FINAL_QA_EVIDENCE/gpu/candidate-source.json')['files']}
    protected_source=[]
    head=git('rev-parse','HEAD').decode().strip()
    for n in before:
        rel='p09/payload/extension/'+n;pinned=git('show',PIN+':'+rel)
        require(git('show',head+':'+rel)==pinned,'HEAD_EXECUTABLE_CHANGED')
        require(acl.sha(REPO/rel)==runtime[rel],'ARCHIVED_RUNTIME_SOURCE_CHANGED')
        if n not in NAMES:
            require((root/n).read_bytes().replace(b'\r\n',b'\n')==pinned.replace(b'\r\n',b'\n'),'PROTECTED_SOURCE_MISMATCH')
            protected_source.append({'file':n,'installed_raw_sha256':before[n]['sha256'],'runtime_source_sha256':runtime[rel],'canonical_git_bytes_sha256':digest(pinned),'source_equivalent':True,'raw_bytes_preserved':True})
    backup=work/'backup';backup.mkdir();staged=work/'candidate';staged.mkdir();candidate={};rows=[]
    for n in NAMES:
        rel='p09/payload/extension/'+n;raw=(REPO/rel).read_bytes();pinned=git('show',PIN+':'+rel)
        require(git('show',head+':'+rel)==pinned,'HEAD_EXECUTABLE_CHANGED')
        require(raw.replace(b'\r\n',b'\n')==pinned.replace(b'\r\n',b'\n') and digest(raw)==runtime[rel],'RUNTIME_CANDIDATE_MISMATCH')
        candidate[n]=raw;bytes_copy((root/n).read_bytes(),backup/n);bytes_copy(raw,staged/n)
        require(acl.sha(backup/n)==before[n]['sha256'] and acl.sha(staged/n)==digest(raw),'BACKUP_OR_CANDIDATE_COPY')
        rows.append({'file':n,'before_sha256':before[n]['sha256'],'candidate_sha256':digest(raw),'git_blob_bytes_sha256':digest(pinned),'runtime_bytes_exact':True,'source_pin':PIN,'installed_before_after_unchanged':True})
    private={'source_pin':PIN,'report_head':head,'root':str(root),'parent':parent,'installed':before,'backup_sha256':{n:acl.sha(backup/n) for n in NAMES},'candidate_sha256':{n:acl.sha(staged/n) for n in NAMES}}
    write(work/'manifest.private.json',private);require(read(work/'manifest.private.json')==private,'BACKUP_MANIFEST_ROUNDTRIP')
    restricted=snap(work);require(restricted['protected'] and len(restricted['aces'])==2 and {a['sid'] for a in restricted['aces']}=={'S-1-5-18',restricted['owner']},'PRIVATE_BACKUP_ACL')
    private_objects=[work/'manifest.private.json',backup,staged,*backup.iterdir(),*staged.iterdir()]
    require(all({a['sid'] for a in snap(p)['aces']}=={'S-1-5-18',restricted['owner']} and all(a['type']==0 for a in snap(p)['aces']) for p in private_objects),'BACKUP_CHILD_ACL')
    scratch=scratch_roundtrip(work/'scratch',{n:before[n] for n in NAMES},candidate,{n:(backup/n).read_bytes() for n in NAMES})
    for n in NAMES:require(acl.sha(backup/n)==before[n]['sha256'] and acl.sha(staged/n)==digest(candidate[n]),'BACKUP_CHANGED_DURING_TEST')
    require(all({a['sid'] for a in snap(p)['aces']}=={'S-1-5-18',restricted['owner']} and all(a['type']==0 for a in snap(p)['aces']) for p in private_objects),'BACKUP_CHILD_ACL_CHANGED')
    require(inventory(root)==before and snap(root)==parent,'INSTALLED_CHANGED_DURING_PREFLIGHT')
    write(work/'after.private.json',{'installed':inventory(root),'parent':snap(root)})
    write(out/'cohort.json',rows);write(out/'scratch.json',scratch)
    write(out/'protected-25.json',protected_source)
    write(out/'inventory.json',{'source_pin':PIN,'report_head':head,'extension_id':ID,'files':{n:{'sha256':v['sha256'],'same_as_accepted_P01':True,'security_and_metadata_unchanged':True} for n,v in before.items()},'total':28,'protected_count':25,'per_file_security_captured':28,'parent_siblings_inheritance_proven':True,'installed_writes':0,'staging_in_installed_directory':False,'private_backup_files':3,'backup_owner_SYSTEM_only':True,'backup_manifest_roundtrip':'PASS','backup_reverified_after_scratch':True,'same_filesystem':root.stat().st_dev==work.stat().st_dev,'SACL':'UNVERIFIED_NO_PRIVILEGE_REQUEST','Chrome_loaded_root_and_idle':'OWNER_CONFIRMATION_REQUIRED_SEPARATELY'})
    print(json.dumps({'phase':'PREPARED_NOT_APPLIED','files':28,'replacement_files':3,'protected':25,'scratch':'PASS','installed_writes':0}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--out',required=True);a=p.parse_args();prepare(a.work,a.out)
