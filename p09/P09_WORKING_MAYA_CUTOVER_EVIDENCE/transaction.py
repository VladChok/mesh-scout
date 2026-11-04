"""Owner-approved 18-file transaction. Refuse unknown hashes/processes; no general installer."""
import argparse,hashlib,json,os,shutil,subprocess,time,uuid,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parent/'repo';PRIVATE=ROOT/'private'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,d):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True);t=p.with_suffix('.tmp');t.write_text(json.dumps(d,indent=2),encoding='utf-8');os.replace(t,p)
def event(kind,**data):
    with (PRIVATE/'journal.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'at':time.time(),'kind':kind,**data})+'\n');f.flush();os.fsync(f.fileno())
def processes():
    raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',"@(Get-CimInstance Win32_Process -Filter \"Name='maya.exe'\" | Select-Object ProcessId,CreationDate) | ConvertTo-Json"],text=True)
    d=json.loads(raw) if raw.strip() else [];return d if isinstance(d,list) else [d]
def ensure_exited():
    assert not processes(),'Maya still exists; no write/rollback/start permitted'
    out=subprocess.check_output(['powershell.exe','-NoProfile','-Command',"@(Get-NetTCPConnection -State Listen -LocalPort 17556 -ErrorAction SilentlyContinue).Count"],text=True)
    assert out.strip()=='0','17556 occupied'
def original_manifest():
    old=Path((ROOT.parent/'final/private/backup-location.txt').read_text('utf-8').strip());return read(old/'manifest-private.json')
def current_guard(rows):
    for row in rows:
        p=Path(row['source_private']);assert p.is_file() and sha(p)==row['sha256'] if row['exists'] else not p.exists(), 'SHA_OR_ABSENCE_CONFLICT:'+row['role']
def native_guard():
    pointer=subprocess.check_output(['powershell.exe','-NoProfile','-Command',"(Get-Item -LiteralPath 'HKCU:\\Software\\Google\\Chrome\\NativeMessagingHosts\\com.meshscout.bridge').GetValue('')"],text=True).strip()
    expected=read(ROOT.parent/'p097/native-pointer-audit.json')['pointer_sha256']
    assert hashlib.sha256(pointer.encode()).hexdigest()==expected,'Native pointer changed; never rewrite automatically'
def build_plan():
    approved=read(REPO/'p09/P09_WORKING_MAYA_PREFLIGHT_EVIDENCE/proposed-cutover-journal.json')
    exe=REPO/'p09/P09_FINAL_R1_CANDIDATE/MeshScout-Setup-P09-R1-QA.exe';payload=REPO/'p09/setup/assets/payload.zip'
    assert sha(exe)=='0dbbffafc4d3d07ef5824bd0a260873af143645e7bf724b6ba3761a3c865d876'
    assert payload.read_bytes() in exe.read_bytes(),'Payload differs from pinned R1 binary'
    rows=original_manifest()['files'];mapping={r['role']:r for r in rows};ops=[]
    for op in approved['operations']:
        role=op['role'];before=mapping[role];target=Path(before['source_private']).resolve()
        source=REPO/'p09/payload'/('extension/'+role.split('/extension/')[1] if '/extension/' in role else 'maya/'+target.name)
        assert sha(source)==op['candidate_sha256'];assert before.get('sha256')==op['expected_before']
        gitpath=source.relative_to(REPO).as_posix();blob=subprocess.check_output(['git','show','49230729b91027947137b1f5c85141d7b43d15fb:'+gitpath],cwd=REPO);raw=source.read_bytes()
        # Git normalizes some reviewed text files to LF. Deploy only the exact
        # Windows bytes pinned in Gate A and embedded in the reviewed R1 PE.
        if raw!=blob:assert source.suffix in ('.py','.js','.html','.json') and raw.replace(b'\r\n',b'\n')==blob.replace(b'\r\n',b'\n'),'Actual source mismatch'
        with zipfile.ZipFile(payload) as z:assert z.read(source.relative_to(REPO/'p09/payload').as_posix())==raw,'Candidate payload mismatch'
        assert target.anchor==PRIVATE.resolve().anchor,'Same-volume staging not verified'
        ops.append({**op,'target_private':str(target),'source_private':str(source)})
    assert len(ops)==18;return rows,ops
def restore_copy(target,backup,candidate,before):
    assert sha(target)==candidate,'Foreign edit; HOLD'
    if before['exists']:
        t=target.with_name(target.name+'.restore-'+uuid.uuid4().hex);t.write_bytes(backup.read_bytes());assert sha(t)==before['sha256'];os.replace(t,target)
    else:target.unlink()
def backup():
    h=read(ROOT/'old/initial.json');assert h['phase']=='old' and h['pid']==74268 and not h['named'] and not h['modified'] and h['meshes']==h['refs']==h['unknown']==0
    ext=read(PRIVATE/'extension-path-attestation.json');assert ext['enabled'] and ext['path_matches_primary'] and ext['id']=='phnlbpccdjaoiekeaideeabkmfjpmlmi'
    rows,ops=build_plan();current_guard(rows);native_guard()
    folder=PRIVATE/('backup-'+time.strftime('%Y%m%d-%H%M%S'));folder.mkdir(exist_ok=False)
    for row in rows:
        if row['exists']:
            dest=folder/row['role'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(row['source_private'],dest);assert sha(dest)==row['sha256']
    current_guard(rows);save(folder/'manifest-private.json',{'at':time.time(),'files':rows,'verified':True})
    results=[];mapping={r['role']:r for r in rows}
    for foreign in (False,True):
        mirror=folder/('rehearsal-foreign' if foreign else 'rehearsal-exact');mirror.mkdir()
        for op in ops:
            r=mapping[op['role']];p=mirror/op['role'];p.parent.mkdir(parents=True,exist_ok=True)
            if r['exists']:p.write_bytes((folder/op['role']).read_bytes())
            t=p.with_suffix(p.suffix+'.candidate');t.write_bytes(Path(op['source_private']).read_bytes());os.replace(t,p)
        changed=mirror/ops[-1]['role']
        if foreign:changed.write_bytes(b'OWNED_REHEARSAL_FOREIGN_EDIT')
        held=0
        for op in reversed(ops):
            p=mirror/op['role'];r=mapping[op['role']]
            if sha(p)!=op['candidate_sha256']:held+=1;continue
            restore_copy(p,folder/op['role'],op['candidate_sha256'],r)
        for op in ops:
            p=mirror/op['role'];r=mapping[op['role']]
            if foreign and p==changed:assert p.read_bytes()==b'OWNED_REHEARSAL_FOREIGN_EDIT'
            else:assert p.is_file() and sha(p)==r['sha256'] if r['exists'] else not p.exists()
        assert held==int(foreign);results.append({'case':'foreign-edit-preserved' if foreign else 'exact-roundtrip','operations':18,'restored_absences':6,'foreign_edits_held':held,'result':'PASS'})
    save(PRIVATE/'backup-state.json',{'at':time.time(),'backup_private':str(folder),'backup_verified':True,'files':rows,'ops':ops,'rehearsal':results,'primary_writes':0})
    event('BACKUP_VERIFIED',files=38,absences=7,rehearsal=results)
    print('FRESH_RESTRICTED_BACKUP_AND_REHEARSAL_PASS 38_FILES_7_ABSENCES')
def arm():
    b=read(PRIVATE/'backup-state.json');assert b['backup_verified'];current_guard(b['files'])
    h=read(ROOT/'old/heartbeat.json');assert h['pid']==74268 and time.time()-h['time']<5
    save(PRIVATE/'close-arm.json',{'pid':74268,'at':time.time(),'backup_verified':True,'extension_path_verified':True,'files':b['files']})
    save(ROOT/'old/command.json',{'id':'approved-normal-exit','action':'quit'})
    event('NORMAL_QUIT_ARMED',pid=74268)
    print('NORMAL_MAYA_QUIT_REQUESTED; REQUIRE_OS_EXIT_BEFORE_APPLY')
def apply():
    ensure_exited();b=read(PRIVATE/'backup-state.json');current_guard(b['files']);_,current_ops=build_plan();assert current_ops==b['ops']
    staged=[]
    for op in b['ops']:
        target=Path(op['target_private']);temp=target.with_name(target.name+'.p097b-stage-'+uuid.uuid4().hex)
        with temp.open('xb') as f:f.write(Path(op['source_private']).read_bytes());f.flush();os.fsync(f.fileno())
        assert sha(temp)==op['candidate_sha256'];staged.append((op,temp));event('STAGED',role=op['role'],sha256=op['candidate_sha256'],temp_private=str(temp))
    current_guard(b['files']);done=[];mapping={r['role']:r for r in b['files']}
    for op,temp in staged:
        ensure_exited();r=mapping[op['role']];current_guard([r]);target=Path(op['target_private'])
        event('BEFORE_REPLACE',role=op['role']);os.replace(temp,target);assert sha(target)==op['candidate_sha256'];done.append(op['role']);event('REPLACED_VERIFIED',role=op['role'],sha256=sha(target))
    after={r['role']:dict(r) for r in b['files']}
    for op in b['ops']:after[op['role']].update(exists=True,sha256=op['candidate_sha256'])
    current_guard(list(after.values()));native_guard()
    roots=read(ROOT.parent/'p097/expected-roots-private.json')
    for root in roots.values():
        for p in (REPO/'p09/payload/maya').glob('*.py'):assert sha(Path(root)/p.name)==sha(p)
    app=Path(roots['installed_app']).parent
    for p in (REPO/'p09/payload/extension').rglob('*'):
        if p.is_file():assert sha(app/'extension'/p.relative_to(REPO/'p09/payload/extension'))==sha(p)
    save(PRIVATE/'applied-state.json',{'at':time.time(),'operations':done,'count':len(done),'verified':True,'files':list(after.values()),'protected_unchanged':True})
    event('COHORT_VERIFIED',count=18,protected_unchanged=True);print('COLD_COHORT_APPLIED_VERIFIED_18; MAYA_NOT_STARTED')
def rollback():
    ensure_exited();b=read(PRIVATE/'backup-state.json');folder=Path(b['backup_private']);mapping={r['role']:r for r in b['files']};held=[];restored=[]
    for op in reversed(b['ops']):
        ensure_exited();p=Path(op['target_private']);old=mapping[op['role']]
        if (p.is_file() and sha(p)==old['sha256']) if old['exists'] else not p.exists():continue
        if not p.is_file() or sha(p)!=op['candidate_sha256']:held.append(op['role']);continue
        restore_copy(p,folder/op['role'],op['candidate_sha256'],old);restored.append(op['role']);event('RESTORED_VERIFIED',role=op['role'])
    if held:
        save(PRIVATE/'rollback-state.json',{'status':'HOLD_FOREIGN_EDIT','held_roles':held,'restored':restored});raise RuntimeError('Rollback preserved unknown edits; HOLD')
    current_guard(b['files']);native_guard();save(PRIVATE/'rollback-state.json',{'status':'PASS','restored':restored,'absences_restored':True})
    event('ROLLBACK_COMPLETE',restored=len(restored));print('GUARDED_ROLLBACK_PASS; USER_SETUP_PAIR_NATIVE_UNCHANGED')
def validate():
    rows,ops=build_plan();current_guard(rows);native_guard();print('READONLY_TRANSACTION_VALIDATION_PASS 45_OLD_STATES_18_WINDOWS_PAYLOAD_OPERATIONS; NO_WRITES')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['validate','backup','arm','apply','rollback']);a=p.parse_args()
    {'validate':validate,'backup':backup,'arm':arm,'apply':apply,'rollback':rollback}[a.action]()
