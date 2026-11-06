"""Exact3 cold replacements: one Maya Receiver and two extension files.
No Chrome profile/DB/API, GUI, HTTP, process mutation or installed ACL setters.
Prepare/copy rehearsal require genuine owner Off/idle + OS cold. Only reviewed
single-use apply changes installed bytes; a failure never retries/rolls back.
"""
from pathlib import Path
import argparse,ctypes,hashlib,importlib.util,json,os,time,uuid
ROOT=Path(__file__).resolve().parent;WORK=ROOT.parents[1]
PRIVATE=ROOT/'private';PUBLIC=ROOT/'public';SCRATCH=ROOT/'scratch'
OLD=WORK/'p033-legacy-undefined/adoption'
spec=importlib.util.spec_from_file_location('accepted_install11',WORK/'p032-g1-adoption/install11.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
c=h.c;p=h.p;require=h.require;read=h.read;write=h.write
ROOTS={'extension':h.EXT,'maya':h.USER}
PROPOSAL=ROOT.parent/'adoption-manifest.json'
PROPOSAL_SHA='50748a59b33e1e7a1be5f77ecdb8e8db2c9b80c34054ff7769be59085b85be40'
OLD_MANIFEST_SHA='d6f9ebe0bc248e3ee37ba9e90df82635194611c2cca2264ff5f11026b796051a'
OLD_AFTER_SHA='1e0762f8b30956f24555f5a13726a2f8a70b790beedc601a6982fda717408f68'
OLD_HELPER_SHA='32ad50ad610e12d6467866e2e4499b4bd0b19919ad3f887bfad0cee2965e0e24'
OLD15=WORK/'p033-completion/adoption'
OLD15_MANIFEST_SHA='ea03cecad3a5923cdc773fba8c379bc8be788f623be4c66a57bd297d07b0b6ed'
RECEIVER='maya/mesh_scout_receiver.py'
PINS={
 RECEIVER:('fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48','752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7'),
 'extension/review-retirement.js':('d7b5aabc467281dd3e624d59b621b13bee66e819ee2fa4f7bf4721ce0c4776e1','9d6855a07b1ff2c2eb3e228b26fb2126797059ce76e322a6c6dd8f8937bf90b3'),
 'extension/recovery-machine-cohort.json':('8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f','6da74d7940d496b82ed70494c120c435332a75a223f339323978778a83510d3c')}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def deps():return {**h.dependencies(),'install11.py':sha(h.__file__),'accepted_adopt3.py':sha(OLD/'adopt3.py'),'accepted_adopt15.py':sha(OLD15/'adopt15.py')}
def proposal():
 require(sha(PROPOSAL)==PROPOSAL_SHA and sha(OLD/'adopt3.py')==OLD_HELPER_SHA,'FROZEN_PROPOSAL_OR_PRIMITIVE_HOLD')
 value=read(PROPOSAL);rows={r['domain']+'/'+r['file']:r for r in value['targets']}
 require(len(value['targets'])==3 and set(rows)==set(PINS),'EXACT3_SCOPE_HOLD')
 for key,row in rows.items():
  require(row['operation']=='replace' and row['domain'] in ROOTS and Path(row['file']).name==row['file'] and (row['before_sha256'],row['candidate_sha256'])==PINS[key],'EXACT3_ACTION_OR_PINS_HOLD')
  require(sha(p.no_reparse(ROOT.parent/'integration'/key))==row['candidate_sha256'],'SOURCE_BYTES_CHANGED')
 return rows
def target_path(key):
 role,name=key.split('/',1);require(role in ROOTS and not Path(name).is_absolute() and '..' not in Path(name).parts,'INVENTORY_PATH_HOLD');return ROOTS[role]/name
def target(key):require(key in PINS,'EXACT3_ONLY');return target_path(key)
def private_guard(owner):
 require(PRIVATE.is_dir() and p.snap(p.no_reparse(PRIVATE))['protected'] is True,'PRECREATED_PRIVATE_ROOT_REQUIRED')
 for f in [PRIVATE,*PRIVATE.rglob('*')]:
  s=p.snap(p.no_reparse(f));require(s['owner']==owner and {a['sid'] for a in s['aces']}=={owner,'S-1-5-18'} and all(a['type']==0 for a in s['aces']),'PRIVATE_OWNER_SYSTEM_HOLD')
def gate(m=None):
 path=PRIVATE/'owner-gate.private.json';g=read(path)
 require(g['scope']=='IMAGE16_EXACT3_COLD' and g['provenance']=='OWNER_REPORTED' and g['extension_id']==c.ID,'OWNER_TECHNICAL_GATE_REQUIRED')
 require(g['owner_confirmed_normal_close'] is True and g['owner_reported_off'] is True and g['owner_idle_confirmed'] is True and g['root_match'] is True,'OWNER_COLD_OFF_IDLE_REQUIRED')
 require(type(g['observedUnix']) in (int,float) and 0<g['observedUnix']<=time.time(),'OWNER_GATE_TIME_HOLD')
 require(sha(p.no_reparse(PRIVATE/'owner-evidence.private.json'))==g['evidenceSHA256'],'OWNER_EVIDENCE_CHANGED')
 if m:require(sha(path)==m['ownerGateSHA256'],'OWNER_GATE_CHANGED')
 h.os_cold()
 return {'Off_evidence':'OWNER_REPORTED','idle_evidence':'OWNER_REPORTED','browser_off_verified':False,'Maya_and_17556':'OS_VERIFIED_CLOSED'}
def current():
 groups={r:h.inventory(base) for r,base in ROOTS.items()}
 return groups,{r+'/'+n:(ROOTS[r]/n).stat().st_ino for r,files in groups.items() for n in files}
def roots_snapshot():
 return {'root_ids':{r:b.stat().st_ino for r,b in ROOTS.items()},'parents':{r:p.snap(b) for r,b in ROOTS.items()},'directories':{r:{n:{'snapshot':p.snap(b/n),'id':(b/n).stat().st_ino} for n in h.names(b)} for r,b in ROOTS.items()}}
def protected():
 result=c.protected();recovery=h.USER/'mesh_scout_recovery.py';result[str(recovery)]=p.snap(p.no_reparse(recovery));return result
def expected_protected(m,groups):
 result=dict(m['protected15']);key=str(target(RECEIVER));require(key in result,'RECEIVER_PROTECTED_RECORD_REQUIRED');result[key]=groups['maya']['mesh_scout_receiver.py'];return result
def accepted_guard(groups,ids):
 require(sha(OLD/'private/manifest.private.json')==OLD_MANIFEST_SHA and sha(OLD/'private/after.private.json')==OLD_AFTER_SHA,'ACCEPTED3_EVIDENCE_CHANGED')
 require(sha(OLD15/'private/manifest.private.json')==OLD15_MANIFEST_SHA,'ACCEPTED_MAYA_ROOT_EVIDENCE_CHANGED')
 old=read(OLD/'private/manifest.private.json');after=read(OLD/'private/after.private.json');old15=read(OLD15/'private/manifest.private.json')
 require(read(OLD/'private/journal.private.json')['status']=='COMPLETE3_VERIFIED_NOT_ACTIVATED','ACCEPTED3_COMPLETION_REQUIRED')
 require(c.owner_token()==old['owner']==old15['owner'],'OWNER_CHANGED')
 require(len(groups['extension'])==44 and groups['extension']==after['installed']['extension'],'ACCEPTED44_SHA_ACL_DRIFT')
 require({k:v for k,v in ids.items() if k.startswith('extension/')}==after['file_ids'],'ACCEPTED44_FILEID_DRIFT')
 for role,previous in [('extension',old),('maya',old15)]:
  base=ROOTS[role];require(base.stat().st_ino==previous['root_ids'][role] and c.security(p.snap(base),previous['parents'][role]),'ACCEPTED_ROOT_DRIFT')
  require(h.names(base)==set(previous['directories'][role]),'ACCEPTED_DIRSET_DRIFT')
  for n,d in previous['directories'][role].items():require((base/n).stat().st_ino==d['id'] and c.security(p.snap(base/n),d['snapshot']),'ACCEPTED_DIRECTORY_DRIFT')
 require(len(after['protected15'])==15 and protected()==after['protected15']==old['protected15'],'PROTECTED_MAYA_PAIR_USERSETUP_DRIFT')
 for name,ident in old['protected_file_ids'].items():require(Path(name).stat().st_ino==ident,'PROTECTED_SOURCE_ID_DRIFT')
 require(h.native()==after['native'],'NATIVE_DRIFT')
 # All Maya files, including normal-startup caches, become an exact fresh cold
 # baseline below. No cache/source changes are waived during this deployment.

def sealed(m):
 private_guard(m['owner']);require(proposal()==m['files'] and deps()==m['dependencies'] and sha(PRIVATE/'proposal.json')==PROPOSAL_SHA,'SEALED_SOURCE_CHANGED')
 for key,row in m['files'].items():require(sha(PRIVATE/'candidate'/key)==row['candidate_sha256'] and sha(PRIVATE/'backup'/key)==row['before_sha256'],'SEALED_BACKUP_OR_CANDIDATE_CHANGED')
 require(h.forensic_binding()==m['retainedForensics'],'RETAINED_FORENSICS_CHANGED')
def guard(m,expected,ids,stage=None):
 require(c.owner_token()==m['owner'],'OWNER_TOKEN_CHANGED')
 for role,base in ROOTS.items():
  require(p.no_reparse(base).stat().st_ino==m['root_ids'][role] and c.security(p.snap(base),m['parents'][role]),'ROOT_ID_OR_ACL_CHANGED')
  require(h.names(base)==set(m['directories'][role]),'DIRECTORY_SET_CHANGED')
  for n,d in m['directories'][role].items():require((base/n).stat().st_ino==d['id'] and c.security(p.snap(base/n),d['snapshot']),'DIRECTORY_ID_OR_ACL_CHANGED')
 actual,_=current()
 if stage:
  role,path,snapshot,ident=stage;require(path.parent==ROOTS[role] and path.name.startswith('.meshscout-p033-stage-') and p.snap(path)==snapshot and path.stat().st_ino==ident,'OWN_STAGE_CHANGED');require(actual[role].pop(path.name,None)==snapshot,'STAGE_INVENTORY_HOLD')
 require(actual==expected,'FULL_TWO_ROOT_INVENTORY_DRIFT')
 for key,ident in ids.items():require(target_path(key).stat().st_ino==ident,'FILEID_DRIFT')
 require(protected()==expected_protected(m,expected) and h.native()==m['native'],'PROTECTED_OR_NATIVE_DRIFT')
 for name,ident in m['protected_file_ids'].items():
  wanted=ids[RECEIVER] if name==str(target(RECEIVER)) else ident
  require(Path(name).stat().st_ino==wanted,'PROTECTED_FILEID_DRIFT')
 sealed(m)
def prepare():
 owner=c.owner_token();private_guard(owner);require(not (PRIVATE/'manifest.private.json').exists() and not PUBLIC.exists(),'ONE_PREPARE_ONLY');gate();rows=proposal();groups,ids=current();accepted_guard(groups,ids)
 for key,row in rows.items():require(groups[row['domain']][row['file']]['sha256']==row['before_sha256'],'EXPECTED_OLD_SHA_HOLD')
 protections=protected();m={'owner':owner,'createdUTC':c.stamp(),'files':rows,'installed':groups,'file_ids':ids,'dependencies':deps(),'protected15':protections,'protected_file_ids':{name:Path(name).stat().st_ino for name in protections},'native':h.native(),'retainedForensics':h.forensic_binding(),'ownerGateSHA256':sha(PRIVATE/'owner-gate.private.json'),'templates':{'extension':groups['extension']['review-store.js'],'maya':groups['maya']['mesh_scout_receiver.py']},**roots_snapshot()}
 for sub in ('backup','candidate'):
  for role in ROOTS:(PRIVATE/sub/role).mkdir(parents=True)
 for key in rows:
  p.bytes_copy(target(key).read_bytes(),PRIVATE/'backup'/key);p.bytes_copy((ROOT.parent/'integration'/key).read_bytes(),PRIVATE/'candidate'/key)
 p.bytes_copy(PROPOSAL.read_bytes(),PRIVATE/'proposal.json');write(PRIVATE/'manifest.private.json',m);guard(m,groups,ids);gate(m);PUBLIC.mkdir()
 result={'status':'FRESH_PRIVATE_BACKUP3_COLD_PASS','backup_files':3,'candidate_files':3,'extension_files':44,'Maya_files':len(groups['maya']),'installed_writes':0,'installed_ACL_setters':0,**gate(m),'Maya_mutations':0,'manifestSHA256':sha(PRIVATE/'manifest.private.json'),'helperSHA256':sha(__file__)};write(PUBLIC/'prepared.json',result);print(json.dumps(result))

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
 require(SCRATCH.resolve().is_relative_to(ROOT.resolve()) and all(not SCRATCH.resolve().is_relative_to(v.resolve()) for v in ROOTS.values()),'SCRATCH_BOUNDARY_HOLD');SCRATCH.mkdir();neighbors={};before={}
 for role,t in m['templates'].items():
  base=SCRATCH/role;base.mkdir();require(not t['protected'] and all(a['type']==0 and a['flags']==16 for a in t['aces']),'UNSUPPORTED_TEMPLATE')
  p.acl._set_dacl(base,'D:P'+''.join('(A;OICI;0x%x;;;%s)'%(a['mask'],a['sid']) for a in t['aces']),True)
  p.bytes_copy(b'untouched copy-only neighbor',base/'neighbor');neighbors[role]=(p.snap(base/'neighbor'),(base/'neighbor').stat().st_ino)
 for key,row in m['files'].items():
  role,name=key.split('/',1);base=SCRATCH/role;p.bytes_copy((PRIVATE/'backup'/key).read_bytes(),base/name);before[key]=p.snap(base/name);require(c.security(before[key],m['installed'][role][name]),'SCRATCH_TARGET_ACL_HOLD')
 after={key:replace_only(SCRATCH/key.split('/',1)[0],key,(PRIVATE/'candidate'/key).read_bytes(),before[key]) for key in m['files']}
 for key in reversed(list(m['files'])):
  role,name=key.split('/',1);dest=SCRATCH/role/name;replace_only(SCRATCH/role,key,(PRIVATE/'backup'/key).read_bytes(),after[key]);p.file_times(dest,before[key]['file_times']);require(p.snap(dest)==before[key],'SCRATCH_REVERSE_NOT_EXACT')
 for role,(snapshot,ident) in neighbors.items():require(p.snap(SCRATCH/role/'neighbor')==snapshot and (SCRATCH/role/'neighbor').stat().st_ino==ident,'SCRATCH_NEIGHBOR_CHANGED')
 guard(m,m['installed'],m['file_ids']);gate(m)
 result={'status':'PASS_EXACT3_COLD_COPY_FORWARD_REVERSE','helperSHA256':sha(__file__),'manifestSHA256':sha(PRIVATE/'manifest.private.json'),'dependencies':deps(),'targets':3,'forward_replacements':3,'reverse_replacements':3,'SHA_ACL_owner_metadata_restored':True,'neighbors_unchanged':True,'installed_writes':0,'rollback_original_FileID_claim':False};write(PUBLIC/'scratch.json',result);print(json.dumps(result))
def review_gate(m):
 a=read(ROOT/'review/approval.json');s=read(PUBLIC/'scratch.json')
 require(a['status']=='PASS_FROZEN_EXACT3_COLD_HELPER' and a['helperSHA256']==sha(__file__) and a['manifestSHA256']==sha(PRIVATE/'manifest.private.json') and a['scratchSHA256']==sha(PUBLIC/'scratch.json') and a['dependencies']==deps(),'INDEPENDENT_FROZEN_REVIEW_REQUIRED')
 require(s['status']=='PASS_EXACT3_COLD_COPY_FORWARD_REVERSE' and s['targets']==3 and s['installed_writes']==0 and s['helperSHA256']==sha(__file__) and s['manifestSHA256']==sha(PRIVATE/'manifest.private.json') and s['dependencies']==deps(),'FROZEN_ROUNDTRIP_REQUIRED');require(m==read(PRIVATE/'manifest.private.json'),'MANIFEST_DRIFT');gate(m)
def journal_save(value,first=False):
 dest=PRIVATE/'journal.private.json'
 if first:write(dest,value)
 else:
  tmp=PRIVATE/'journal.tmp';require(not tmp.exists(),'JOURNAL_CONFLICT')
  with tmp.open('x',encoding='utf8',newline='\n') as stream:json.dump(value,stream,indent=2);stream.flush();os.fsync(stream.fileno())
  os.replace(tmp,dest)
 require(read(dest)==value,'JOURNAL_READBACK_HOLD')
def apply():
 require(not (PRIVATE/'journal.private.json').exists(),'ONE_APPLY_ONLY');m=read(PRIVATE/'manifest.private.json');expected={r:dict(v) for r,v in m['installed'].items()};ids=dict(m['file_ids']);review_gate(m);guard(m,expected,ids)
 j={'status':'APPLYING_EXACT3_COLD','startedUTC':c.stamp(),'entries':[]};journal_save(j,True)
 try:
  for key,row in m['files'].items():
   role,name=key.split('/',1);review_gate(m);guard(m,expected,ids);before=expected[role][name];require(before['sha256']==row['before_sha256'],'EXPECTED_BEFORE_HOLD')
   j['entries'].append({'target':key,'phase':'INTENT','before':before,'beforeFileID':ids[key]});journal_save(j)
   def staged(path,snapshot,ident):
    j['entries'][-1].update(stage_name=path.name,stage_snapshot=snapshot,stage_FileID=ident);journal_save(j);review_gate(m);guard(m,expected,ids,(role,path,snapshot,ident))
   expected[role][name]=replace_only(ROOTS[role],key,(PRIVATE/'candidate'/key).read_bytes(),before,staged);ids[key]=target(key).stat().st_ino;j['entries'][-1].update(phase='VERIFIED',after=expected[role][name],FileID=ids[key]);journal_save(j);guard(m,expected,ids)
  require(len(j['entries'])==3 and len(expected['extension'])==44,'FINAL_EXACT3_SCOPE_HOLD');review_gate(m);guard(m,expected,ids)
 except Exception as error:
  j.update(status='HOLD_CONSUMERS_OFF_NO_RETRY_NO_BLIND_ROLLBACK',error_type=type(error).__name__);journal_save(j);raise
 j.update(status='COMPLETE3_COLD_VERIFIED_NOT_ACTIVATED',finishedUTC=c.stamp());journal_save(j);write(PRIVATE/'after.private.json',{'installed':expected,'file_ids':ids,'protected15':protected(),'native':h.native()})
 result={'status':'PASS_EXACT3_COLD_NOT_ACTIVATED','replaced':3,'created':0,'extension_files':44,'extension_replaced':2,'extension_untouched':42,'Maya_replaced':1,'Maya_untouched':len(expected['maya'])-1,'protected14_and_expected_receiver_preserved':True,'native_unchanged':True,'installed_ACL_setters':0,'Maya_mutations':0,'Chrome_profile_or_DB_reads':0,'Chrome_activation':False,'archive':'NOT_RUN','Send':'NOT_RUN',**gate(m)};write(PUBLIC/'installed.json',result);print(json.dumps(result))
def verify():
 m=read(PRIVATE/'manifest.private.json');require(read(PRIVATE/'journal.private.json')['status']=='COMPLETE3_COLD_VERIFIED_NOT_ACTIVATED','NOT_COMPLETE3');after=read(PRIVATE/'after.private.json');gate(m);guard(m,after['installed'],after['file_ids']);require(after['protected15']==expected_protected(m,after['installed']) and after['native']==m['native'],'AFTER_PROTECTED_RECORD_DRIFT');print('EXACT3_COLD_SHA_ACL_FILEIDS_PROTECTED_PASS')
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','scratch','apply','verify']);args=parser.parse_args()
 try:globals()[args.mode]()
 except Exception as error:print('EXACT3_COLD_HOLD',type(error).__name__,str(error) if isinstance(error,p.acl.GuardError) else 'PRIVATE_RECONCILIATION_REQUIRED_NO_RETRY');raise SystemExit(1)
