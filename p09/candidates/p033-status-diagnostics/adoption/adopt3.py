"""Exact three extension replacements; no Chrome profile, DB, GUI, HTTP or Maya calls.
Owner-reported Off/idle is a technical gate, not a browser or OS verification claim.
Prepare/scratch are workspace only; apply is single-use with frozen independent review.
No installed ACL setters, consumer lifecycle calls, retry or automatic rollback.
"""
from pathlib import Path
import argparse,ctypes,hashlib,importlib.util,json,os,sys,time,uuid
ROOT=Path(__file__).resolve().parent;WORK=ROOT.parents[1]
PRIVATE=ROOT/'private';PUBLIC=ROOT/'public';SCRATCH=ROOT/'scratch'
OLD=WORK/'p033-completion/adoption'
spec=importlib.util.spec_from_file_location('accepted_install11',WORK/'p032-g1-adoption/install11.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
c=h.c;p=h.p;require=h.require;read=h.read;write=h.write
ROOTS={'extension':h.EXT}
PROPOSAL=ROOT.parent/'adoption-manifest.json'
PROPOSAL_SHA='4ad891abe4b8ab430c67473bc2c121ea0bba922c4d75da1670600adbcf4b68fe'
OLD_MANIFEST_SHA='ea03cecad3a5923cdc773fba8c379bc8be788f623be4c66a57bd297d07b0b6ed'
OLD_AFTER_SHA='0988105857fefe4db0b951e13e5a317c306f7b4a97ab6f450e425d903bbe1239'
OLD_HELPER_SHA='9ab82c5c69714272f87e071099adb0864940b61945027b32dc6efb928808ab27'
PINS={
 'extension/review-retirement.js':('5e4f869fd4b4613255c3c7974922f548aa56604b2b65a3d8bec06698c1161bbf','d2ef2e28a1a337cceeb7cad650e332a513ea70f949b895f08ebe7c9d53e54f6a'),
 'extension/recovery-ui.js':('a25426a2312a2e4b6f24ca070a56567beef103dbe91dc36e319c62d86306c399','638dd87b02f2cd2cc4b14ff1bfc58f29299b8b9b67c01a3a8b1563751b3da3a4'),
 'extension/recovery-machine-cohort.json':('79a874b3b52b3b011ba14fcec2eca1c0477dcfefaa9a8a480603ec2894451dac','7608c823645b354262a716da094eded852056f6e85c78d98c996b8f3b8ac122e')}
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def deps():return {**h.dependencies(),'install11.py':sha(h.__file__),'accepted_adopt15.py':sha(OLD/'adopt15.py')}
def proposal():
 require(sha(PROPOSAL)==PROPOSAL_SHA and sha(OLD/'adopt15.py')==OLD_HELPER_SHA,'FROZEN_PROPOSAL_OR_PRIMITIVE_HOLD')
 value=read(PROPOSAL);rows={r['domain']+'/'+r['file']:r for r in value['targets']}
 require(len(value['targets'])==3 and set(rows)==set(PINS),'EXACT3_SCOPE_HOLD')
 for key,row in rows.items():
  require(row['operation']=='replace' and row['domain']=='extension' and Path(row['file']).name==row['file'] and (row['before_sha256'],row['candidate_sha256'])==PINS[key],'EXACT3_ACTION_OR_PINS_HOLD')
  require(sha(p.no_reparse(ROOT.parent/key))==row['candidate_sha256'],'SOURCE_BYTES_CHANGED')
 return rows
def target(key):
 require(key in PINS,'EXACT3_ONLY');return h.EXT/key.split('/',1)[1]
def private_guard(owner):
 require(PRIVATE.is_dir() and p.snap(p.no_reparse(PRIVATE))['protected'] is True,'PRECREATED_PRIVATE_ROOT_REQUIRED')
 for f in [PRIVATE,*PRIVATE.rglob('*')]:
  s=p.snap(p.no_reparse(f));require(s['owner']==owner and {a['sid'] for a in s['aces']}=={owner,'S-1-5-18'} and all(a['type']==0 for a in s['aces']),'PRIVATE_OWNER_SYSTEM_HOLD')
def gate(m=None):
 path=PRIVATE/'owner-gate.private.json';g=read(path)
 require(g['scope']=='EXTENSION_STATUS_DIAGNOSTICS_EXACT3' and g['provenance']=='OWNER_REPORTED' and g['extension_id']==c.ID,'OWNER_TECHNICAL_GATE_REQUIRED')
 require(g['owner_reported_off'] is True and g['owner_idle_confirmed'] is True and g['root_match'] is True,'OWNER_OFF_IDLE_ROOT_REQUIRED')
 require(type(g['observedUnix']) in (int,float) and 0<g['observedUnix']<=time.time(),'OWNER_GATE_TIME_HOLD')
 require(sha(p.no_reparse(PRIVATE/'owner-evidence.private.json'))==g['evidenceSHA256'],'OWNER_EVIDENCE_CHANGED')
 if m:require(sha(path)==m['ownerGateSHA256'],'OWNER_GATE_CHANGED')
 return {'Off_evidence':'OWNER_REPORTED','idle_evidence':'OWNER_REPORTED','browser_or_OS_off_verified':False}
def current():
 files=h.inventory(h.EXT);return {'extension':files},{'extension/'+n:(h.EXT/n).stat().st_ino for n in files}
def roots_snapshot():
 return {'root_ids':{'extension':h.EXT.stat().st_ino},'parents':{'extension':p.snap(h.EXT)},'directories':{'extension':{n:{'snapshot':p.snap(h.EXT/n),'id':(h.EXT/n).stat().st_ino} for n in h.names(h.EXT)}}}
def protected():
 result=c.protected();recovery=h.USER/'mesh_scout_recovery.py';result[str(recovery)]=p.snap(p.no_reparse(recovery));return result
def accepted_guard(groups,ids):
 require(sha(OLD/'private/manifest.private.json')==OLD_MANIFEST_SHA and sha(OLD/'private/after.private.json')==OLD_AFTER_SHA,'ACCEPTED15_EVIDENCE_CHANGED')
 old=read(OLD/'private/manifest.private.json');after=read(OLD/'private/after.private.json')
 require(read(OLD/'private/journal.private.json')['status']=='COMPLETE15_VERIFIED_NOT_ACTIVATED','ACCEPTED15_COMPLETION_REQUIRED')
 require(c.owner_token()==old['owner'],'OWNER_CHANGED')
 require(len(groups['extension'])==44 and groups['extension']==after['installed']['extension'],'ACCEPTED44_SHA_ACL_DRIFT')
 require(ids=={k:v for k,v in after['file_ids'].items() if k.startswith('extension/')},'ACCEPTED44_FILEID_DRIFT')
 require(h.EXT.stat().st_ino==old['root_ids']['extension'] and c.security(p.snap(h.EXT),old['parents']['extension']),'ACCEPTED_ROOT_DRIFT')
 require(h.names(h.EXT)==set(old['directories']['extension']),'ACCEPTED_DIRSET_DRIFT')
 for n,d in old['directories']['extension'].items():require((h.EXT/n).stat().st_ino==d['id'] and c.security(p.snap(h.EXT/n),d['snapshot']),'ACCEPTED_DIRECTORY_DRIFT')
 expected=dict(after['protected12'])
 for name in ('mesh_scout_receiver.py','mesh_scout_clean_maya.py','mesh_scout_recovery.py'):expected[str(h.USER/name)]=after['installed']['maya'][name]
 require(len(expected)==15 and protected()==expected,'PAIR_MAYA_SCRIPTS_USERSETUP_DRIFT')
 for name in after['installed']['maya']:
  if name.endswith('.py') and not '/' in name:require((h.USER/name).stat().st_ino==after['file_ids']['maya/'+name] and p.snap(h.USER/name)==after['installed']['maya'][name],'MAYA_SOURCE_ID_OR_BYTES_DRIFT')
 require(h.native()==after['native'],'NATIVE_DRIFT')
def sealed(m):
 private_guard(m['owner']);require(proposal()==m['files'] and deps()==m['dependencies'] and sha(PRIVATE/'proposal.json')==PROPOSAL_SHA,'SEALED_SOURCE_CHANGED')
 for key,row in m['files'].items():require(sha(PRIVATE/'candidate'/key)==row['candidate_sha256'] and sha(PRIVATE/'backup'/key)==row['before_sha256'],'SEALED_BACKUP_OR_CANDIDATE_CHANGED')
 require(h.forensic_binding()==m['retainedForensics'],'RETAINED_FORENSICS_CHANGED')
def guard(m,expected,ids,stage=None):
 require(c.owner_token()==m['owner'],'OWNER_TOKEN_CHANGED');require(p.no_reparse(h.EXT).stat().st_ino==m['root_ids']['extension'] and c.security(p.snap(h.EXT),m['parents']['extension']),'ROOT_ID_OR_ACL_CHANGED')
 require(h.names(h.EXT)==set(m['directories']['extension']),'DIRECTORY_SET_CHANGED')
 for n,d in m['directories']['extension'].items():require((h.EXT/n).stat().st_ino==d['id'] and c.security(p.snap(h.EXT/n),d['snapshot']),'DIRECTORY_ID_OR_ACL_CHANGED')
 actual,_=current()
 if stage:
  path,snapshot,ident=stage;require(path.parent==h.EXT and path.name.startswith('.meshscout-p033-stage-') and p.snap(path)==snapshot and path.stat().st_ino==ident,'OWN_STAGE_CHANGED');require(actual['extension'].pop(path.name,None)==snapshot,'STAGE_INVENTORY_HOLD')
 require(actual==expected,'EXTENSION_FULL_INVENTORY_DRIFT')
 for key,ident in ids.items():require(target_path(key).stat().st_ino==ident,'EXTENSION_FILEID_DRIFT')
 require(protected()==m['protected15'] and h.native()==m['native'],'PROTECTED_OR_NATIVE_DRIFT')
 for name,ident in m['protected_file_ids'].items():require(Path(name).stat().st_ino==ident,'PROTECTED_FILEID_DRIFT')
 sealed(m)
def target_path(key):
 role,name=key.split('/',1);require(role=='extension' and not Path(name).is_absolute() and '..' not in Path(name).parts,'INVENTORY_PATH_HOLD');return h.EXT/name
def prepare():
 owner=c.owner_token();private_guard(owner);require(not (PRIVATE/'manifest.private.json').exists() and not PUBLIC.exists(),'ONE_PREPARE_ONLY');gate();rows=proposal();groups,ids=current();accepted_guard(groups,ids)
 for key,row in rows.items():require(groups['extension'][row['file']]['sha256']==row['before_sha256'],'EXPECTED_OLD_SHA_HOLD')
 protections=protected();m={'owner':owner,'createdUTC':c.stamp(),'files':rows,'installed':groups,'file_ids':ids,'dependencies':deps(),'protected15':protections,'protected_file_ids':{name:Path(name).stat().st_ino for name in protections},'native':h.native(),'retainedForensics':h.forensic_binding(),'ownerGateSHA256':sha(PRIVATE/'owner-gate.private.json'),'templates':{'extension':groups['extension']['review-store.js']},**roots_snapshot()}
 for sub in ('backup','candidate'):(PRIVATE/sub/'extension').mkdir(parents=True)
 for key in rows:
  p.bytes_copy(target(key).read_bytes(),PRIVATE/'backup'/key);p.bytes_copy((ROOT.parent/key).read_bytes(),PRIVATE/'candidate'/key)
 p.bytes_copy(PROPOSAL.read_bytes(),PRIVATE/'proposal.json');write(PRIVATE/'manifest.private.json',m);guard(m,groups,ids);gate(m);PUBLIC.mkdir()
 result={'status':'FRESH_PRIVATE_BACKUP3_PASS','backup_files':3,'candidate_files':3,'extension_files':44,'installed_writes':0,'installed_ACL_setters':0,**gate(m),'Maya_actions':0,'manifestSHA256':sha(PRIVATE/'manifest.private.json'),'helperSHA256':sha(__file__)};write(PUBLIC/'prepared.json',result);print(json.dumps(result))

# Reviewed adopt15.atomic is inserted below byte-for-byte by the workspace builder.
def atomic(base,key,raw,before,template,check=None):
 role,name=key.split('/',1);require(key in proposal() and base in (ROOTS[role],SCRATCH/role) and Path(name).name==name,'ATOMIC_SCOPE_HOLD');p.no_reparse(base);dest=base/name
 if before is None:require(not dest.exists() and not dest.is_symlink(),'CREATE_CONFLICT');old_id=None
 else:require(p.snap(p.no_reparse(dest))==before,'REPLACE_PRESTATE_DRIFT');old_id=dest.stat().st_ino
 stage=base/('.meshscout-p033-stage-'+uuid.uuid4().hex);p.bytes_copy(raw,stage);snapshot=p.snap(p.no_reparse(stage));ident=stage.stat().st_ino
 require(snapshot['sha256']==p.digest(raw) and c.security(snapshot,before or template) and snapshot['metadata']['attributes']==(before or template)['metadata']['attributes'],'NATURAL_STAGE_HOLD')
 if check:check(stage,snapshot,ident)
 require(p.snap(p.no_reparse(stage))==snapshot and stage.stat().st_ino==ident,'FINAL_STAGE_DRIFT')
 if before is None:
  require(not dest.exists() and not dest.is_symlink(),'FINAL_CREATE_CONFLICT');move=p.acl.kernel.MoveFileExW;move.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_uint32];move.restype=ctypes.c_int
  if not move(str(stage),str(dest),8):raise ctypes.WinError()
 else:
  require(p.snap(p.no_reparse(dest))==before and dest.stat().st_ino==old_id,'FINAL_REPLACE_DRIFT');p.acl.replace_file(dest,stage)
 after=p.snap(p.no_reparse(dest));require(after['sha256']==p.digest(raw) and c.security(after,before or template) and after['metadata']['attributes']==(before or template)['metadata']['attributes'],'ATOMIC_RESULT_HOLD');require(dest.stat().st_ino==ident and not stage.exists(),'ATOMIC_ID_HOLD')
 if before:require(after['file_times']['creation']==before['file_times']['creation'],'CREATION_TIME_HOLD')
 return after

def replace_only(base,key,raw,before,check=None):
 require(key in PINS and isinstance(before,dict) and before.get('sha256') is not None,'EXISTING_EXACT3_REPLACEMENTS_ONLY')
 return atomic(base,key,raw,before,before,check)
def scratch():
 m=read(PRIVATE/'manifest.private.json');gate(m);guard(m,m['installed'],m['file_ids']);require(not SCRATCH.exists(),'ONE_SCRATCH_ONLY')
 require(SCRATCH.resolve().is_relative_to(ROOT.resolve()) and not SCRATCH.resolve().is_relative_to(h.EXT.resolve()),'SCRATCH_BOUNDARY_HOLD');SCRATCH.mkdir();base=SCRATCH/'extension';base.mkdir();template=m['templates']['extension']
 require(not template['protected'] and all(a['type']==0 and a['flags']==16 for a in template['aces']),'UNSUPPORTED_TEMPLATE')
 p.acl._set_dacl(base,'D:P'+''.join('(A;OICI;0x%x;;;%s)'%(a['mask'],a['sid']) for a in template['aces']),True)
 p.bytes_copy(b'untouched copy-only neighbor',base/'neighbor');neighbor=p.snap(base/'neighbor');neighbor_id=(base/'neighbor').stat().st_ino;before={}
 for key in m['files']:
  name=key.split('/',1)[1];p.bytes_copy((PRIVATE/'backup'/key).read_bytes(),base/name);before[key]=p.snap(base/name);require(c.security(before[key],m['installed']['extension'][name]),'SCRATCH_TARGET_ACL_HOLD')
 after={key:replace_only(base,key,(PRIVATE/'candidate'/key).read_bytes(),before[key]) for key in m['files']}
 for key in reversed(list(m['files'])):
  dest=base/key.split('/',1)[1];replace_only(base,key,(PRIVATE/'backup'/key).read_bytes(),after[key]);p.file_times(dest,before[key]['file_times']);require(p.snap(dest)==before[key],'SCRATCH_REVERSE_NOT_EXACT')
 require(p.snap(base/'neighbor')==neighbor and (base/'neighbor').stat().st_ino==neighbor_id,'SCRATCH_NEIGHBOR_CHANGED');guard(m,m['installed'],m['file_ids']);gate(m)
 result={'status':'PASS_EXACT3_COPY_FORWARD_REVERSE','helperSHA256':sha(__file__),'manifestSHA256':sha(PRIVATE/'manifest.private.json'),'dependencies':deps(),'targets':3,'forward_replacements':3,'reverse_replacements':3,'SHA_ACL_owner_metadata_restored':True,'neighbor_unchanged':True,'installed_writes':0,'rollback_original_FileID_claim':False};write(PUBLIC/'scratch.json',result);print(json.dumps(result))
def review_gate(m):
 a=read(ROOT/'review/approval.json');s=read(PUBLIC/'scratch.json')
 require(a['status']=='PASS_FROZEN_EXACT3_HELPER' and a['helperSHA256']==sha(__file__) and a['manifestSHA256']==sha(PRIVATE/'manifest.private.json') and a['scratchSHA256']==sha(PUBLIC/'scratch.json') and a['dependencies']==deps(),'INDEPENDENT_FROZEN_REVIEW_REQUIRED')
 require(s['status']=='PASS_EXACT3_COPY_FORWARD_REVERSE' and s['targets']==3 and s['installed_writes']==0 and s['helperSHA256']==sha(__file__) and s['manifestSHA256']==sha(PRIVATE/'manifest.private.json') and s['dependencies']==deps(),'FROZEN_ROUNDTRIP_REQUIRED');require(m==read(PRIVATE/'manifest.private.json'),'MANIFEST_DRIFT');gate(m)
def journal_save(value,first=False):
 dest=PRIVATE/'journal.private.json'
 if first:write(dest,value)
 else:
  tmp=PRIVATE/'journal.tmp';require(not tmp.exists(),'JOURNAL_CONFLICT')
  with tmp.open('x',encoding='utf8',newline='\n') as stream:json.dump(value,stream,indent=2);stream.flush();os.fsync(stream.fileno())
  os.replace(tmp,dest)
 require(read(dest)==value,'JOURNAL_READBACK_HOLD')
def apply():
 require(not (PRIVATE/'journal.private.json').exists(),'ONE_APPLY_ONLY');m=read(PRIVATE/'manifest.private.json');expected={'extension':dict(m['installed']['extension'])};ids=dict(m['file_ids']);review_gate(m);guard(m,expected,ids)
 j={'status':'APPLYING_EXACT3_EXTENSION_OFF','startedUTC':c.stamp(),'entries':[]};journal_save(j,True)
 try:
  for key,row in m['files'].items():
   name=row['file'];review_gate(m);guard(m,expected,ids);before=expected['extension'][name];require(before['sha256']==row['before_sha256'],'EXPECTED_BEFORE_HOLD')
   j['entries'].append({'target':key,'phase':'INTENT','before':before,'beforeFileID':ids[key]});journal_save(j)
   def staged(path,snapshot,ident):
    j['entries'][-1].update(stage_name=path.name,stage_snapshot=snapshot,stage_FileID=ident);journal_save(j);review_gate(m);guard(m,expected,ids,(path,snapshot,ident))
   expected['extension'][name]=replace_only(h.EXT,key,(PRIVATE/'candidate'/key).read_bytes(),before,staged);ids[key]=target(key).stat().st_ino;j['entries'][-1].update(phase='VERIFIED',after=expected['extension'][name],FileID=ids[key]);journal_save(j);guard(m,expected,ids)
  require(len(j['entries'])==3 and len(expected['extension'])==44,'FINAL_EXACT3_SCOPE_HOLD');review_gate(m);guard(m,expected,ids)
 except Exception as error:
  j.update(status='HOLD_EXTENSION_OFF_NO_RETRY_NO_BLIND_ROLLBACK',error_type=type(error).__name__);journal_save(j);raise
 j.update(status='COMPLETE3_VERIFIED_NOT_ACTIVATED',finishedUTC=c.stamp());journal_save(j);write(PRIVATE/'after.private.json',{'installed':expected,'file_ids':ids,'protected15':protected(),'native':h.native()})
 result={'status':'PASS_EXACT3_EXTENSION_NOT_ACTIVATED','replaced':3,'created':0,'extension_files':44,'extension_untouched':41,'protected15_and_native_unchanged':True,'installed_ACL_setters':0,'Maya_actions':0,'Chrome_profile_or_DB_reads':0,'Chrome_activation':False,'archive':'NOT_RUN','Send':'NOT_RUN',**gate(m)};write(PUBLIC/'installed.json',result);print(json.dumps(result))
def verify():
 m=read(PRIVATE/'manifest.private.json');require(read(PRIVATE/'journal.private.json')['status']=='COMPLETE3_VERIFIED_NOT_ACTIVATED','NOT_COMPLETE3');after=read(PRIVATE/'after.private.json');gate(m);guard(m,after['installed'],after['file_ids']);print('EXACT3_SHA_ACL_FILEIDS_PROTECTED_PASS_EXTENSION_OFF')
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','scratch','apply','verify']);args=parser.parse_args()
 try:globals()[args.mode]()
 except Exception as error:print('EXACT3_HOLD',type(error).__name__,str(error) if isinstance(error,p.acl.GuardError) else 'PRIVATE_RECONCILIATION_REQUIRED_NO_RETRY');raise SystemExit(1)
