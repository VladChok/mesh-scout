"""P03 preflight scratch proof, never a production cutover tool.

All mutable destinations must be NEW descendants of an explicit QA workspace's
work/p03-primary-preflight/scratch. Installed roots are read-only manifest data.
No GUI, DCC, receiver HTTP, registry, native host or installed apply entry point.
"""
import argparse,ctypes,hashlib,json,os,shutil,stat,subprocess,sys,uuid
from pathlib import Path
import p02_primary_preflight as p

def require(ok,code):p.require(ok,code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):return p.read(path)
MAYA_NAMES={'mesh_scout_maya.py','mesh_scout_receiver.py','maya_convert.py','mesh_scout_clean_topology.py','mesh_scout_clean_blender.py','mesh_scout_clean_maya.py'}
EXT_NAMES={'background.js','blender-guide.html','blob-bridge.js','blob-hook.js','collector.html','collector.js','detector.js','direct-bridge.js','direct-page-bridge.js','direct-popup.js','gpu-bridge.js','gpu-glb.js','gpu-hook.js','LICENSE','manifest.json','mesh_scout_blender_bridge_addon.zip','package-core.js','popup.css','popup.html','popup.js','ripper-bridge.js','sha256.js','source-policy.js','zip-store.js','vendor/webglripper/INTEGRATION.md','vendor/webglripper/LICENSE','vendor/webglripper/viewer.js','vendor/webglripper/webglripper.js'}
EXT_NEW={'p03-review-content.js','review-controller.js','review-store.js','review-ui.js','review.css','review.html'}
EXT_CHANGED={'background.js','direct-bridge.js','direct-popup.js','popup.html','ripper-bridge.js','vendor/webglripper/viewer.js','vendor/webglripper/webglripper.js'}
DELTA={'EXTENSION/'+n for n in EXT_NEW|EXT_CHANGED}|{'MAYA_USER_SCRIPTS/'+n for n in {'mesh_scout_maya.py','mesh_scout_receiver.py','maya_convert.py','mesh_scout_clean_maya.py'}}
BASELINE={'EXTENSION/'+n for n in EXT_NAMES}|{r+'/'+n for r in ['MAYA_USER_SCRIPTS','APP_MAYA_MIRROR'] for n in MAYA_NAMES}
PARENTS={'EXTENSION','EXTENSION/vendor','EXTENSION/vendor/webglripper','MAYA_USER_SCRIPTS','APP_MAYA_MIRROR'}

def validated(workspace,manifest):
    workspace=Path(workspace);manifest=Path(manifest)
    require('..' not in workspace.parts and '..' not in manifest.parts,'LEXICAL_TRAVERSAL')
    workspace=workspace.absolute();manifest=manifest.absolute()
    require(workspace.is_dir() and manifest.is_file(),'WORKSPACE_OR_MANIFEST_MISSING')
    workspace=p.no_reparse(workspace);manifest=p.no_reparse(manifest)
    require(workspace==manifest.parents[4] and manifest.parent.parent.name=='private' and manifest.parent.parent.parent.name=='p03-primary-preflight' and manifest.parent.parent.parent.parent.name=='work' and manifest.name=='manifest.private.json','MANIFEST_WORKSPACE_BINDING')
    m=read(manifest)
    require(m.get('source_pin')=='028e110080eef83ca7e88087b5dd52cf533de56f','UNACCEPTED_SOURCE_PIN')
    roles={'EXTENSION','MAYA_USER_SCRIPTS','APP_MAYA_MIRROR'}
    require(set(m['roots'])==set(m['parents'])==set(m['installed'])==roles,'ROOT_ROLE_SCOPE')
    require(set(m['installed']['EXTENSION'])==EXT_NAMES and set(m['installed']['MAYA_USER_SCRIPTS'])==set(m['installed']['APP_MAYA_MIRROR'])==MAYA_NAMES,'BASELINE_ALLOWLIST')
    require(set(m['source'])==DELTA,'DELTA_ALLOWLIST')
    for role,item in m['source'].items():
        expected='A' if role in {'EXTENSION/'+n for n in EXT_NEW} else 'M'
        require(item['status']==expected and len(item['sha256'])==64 and all(c in '0123456789abcdef' for c in item['sha256']),'CANDIDATE_DESCRIPTOR')
    # Every destination is checked before any mkdir, ACL setter, copy or journal.
    for root in [Path(m['roots']['EXTENSION']).parent,*[Path(m['roots'][r]) for r in roles]]:
        root=p.no_reparse(root)
        require(not workspace.is_relative_to(root) and not root.is_relative_to(workspace),'WORKSPACE_INSTALLED_OVERLAP')
    for role,items in m['installed'].items():
        for name,old in items.items():
            file=manifest.parent/'backup'/role/name
            require(file.is_file(),'BACKUP_MISSING');p.no_reparse(file)
            require(p.acl.sha(file)==old['sha256'],'BACKUP_SHA_CHANGED')
    for role,item in m['source'].items():
        file=manifest.parent/'candidate'/role
        require(file.is_file(),'CANDIDATE_MISSING');p.no_reparse(file)
        require(p.acl.sha(file)==item['sha256'],'CANDIDATE_SHA_CHANGED')
    return workspace,manifest,m

def output_path(workspace,out):
    out=Path(out);require('..' not in out.parts,'LEXICAL_TRAVERSAL');out=out.absolute()
    allowed=workspace/'work/p03-primary-preflight'
    require(any(out.is_relative_to(allowed/n) for n in ['public','review']) and out.suffix=='.json','RESULT_OUTPUT_SCOPE')
    require(out.parent.is_dir() and not out.exists(),'NEW_RESULT_PARENT_REQUIRED');p.no_reparse(out.parent)
    return out

class Scratch:
    def __init__(self,workspace,root,manifest):
        workspace,manifest,self.manifest=validated(workspace,manifest)
        self.allowed=workspace/'work/p03-primary-preflight/scratch'
        raw=Path(root)
        require('..' not in raw.parts,'LEXICAL_TRAVERSAL')
        self.root=raw.absolute()
        require(self.root.is_relative_to(self.allowed) and self.root!=self.allowed,'SCRATCH_SCOPE')
        ancestor=self.root.parent
        while not ancestor.exists():ancestor=ancestor.parent
        p.no_reparse(ancestor)
        self.private=manifest.parent
        for installed in self.manifest['roots'].values():
            actual=p.no_reparse(Path(installed))
            require(not self.root.is_relative_to(actual) and not actual.is_relative_to(self.root),'INSTALLED_MUTATION_FORBIDDEN')
        require(not self.root.exists(),'NEW_SCRATCH_REQUIRED')
        self.root.mkdir(parents=True);p.acl.restrict_private_directory(self.root,p.snap(self.root)['owner'])
        self.records=[];self.expected={};self.baseline={};self.parents={};self.new=set();self.recovery_only=False;self.stage_dacl_alignments=0;self.parent_witness={}
        self.operations=list(self.manifest['source'])
        require(len(self.operations)==17 and sum(x.startswith('EXTENSION/') for x in self.operations)==13,'EXACT_17_SCOPE')
        require(sum(self.manifest['source'][x]['status']=='A' for x in self.operations)==6,'EXACT_SIX_NEW')
        require(set(self.manifest['roots'])=={'EXTENSION','MAYA_USER_SCRIPTS','APP_MAYA_MIRROR'},'ROOT_ROLE_SCOPE')
        for role,values in self.manifest['installed'].items():
            target=self.root/role;target.mkdir()
            template=next(iter(values.values()))
            require(all(p.same_security(s,template) for s in values.values()),'PER_DOMAIN_SECURITY_NOT_UNIFORM')
            require(not template['protected'] and all(a['type']==0 and a['flags']==16 for a in template['aces']),'UNSUPPORTED_SOURCE_SECURITY')
            # Faithfully model the ACTUAL directory inheritance, including
            # explicit/duplicated ACEs not present in older existing files.
            parent_template=self.manifest['parents'][role]
            p.acl._set_dacl(target,parent_template['sddl'],True)
            effective=lambda x:[(a['type'],a['flags']&15,a['mask'],a['sid']) for a in x['aces']]
            require(effective(p.snap(target))==effective(parent_template),'ACTUAL_PARENT_INHERITANCE_NOT_REPRODUCED')
            for name,original in values.items():
                path=target/name;path.parent.mkdir(parents=True,exist_ok=True)
                backup=self.private/'backup'/role/name
                require(p.acl.sha(backup)==original['sha256'],'BACKUP_SHA_CHANGED')
                p.bytes_copy(backup.read_bytes(),path)
                if role not in self.parent_witness:self.parent_witness[role]={'actual_parent_ACE_count':len(parent_template['aces']),'natural_new_file_ACE_count':len(p.snap(path)['aces']),'old_file_ACE_count':len(original['aces']),'effective_parent_inheritance_reproduced':True}
                require(p.same_security(p.snap(path),original),'NATURAL_BASELINE_FILE_SECURITY_MISMATCH');self.restore_metadata(path,original)
                require(p.snap(path)==original,'ORIGINAL_FULL_SNAPSHOT_NOT_REPRODUCED')
                self.baseline[role+'/'+name]=original
            for directory in [target,*[x for x in target.rglob('*') if x.is_dir()]]:
                self.parents[directory.relative_to(self.root).as_posix()]=p.snap(directory)
        self.expected=dict(self.baseline);self.guard()
        p.write(self.root/'initial-state.private.json',{'baseline':self.baseline,'parents':self.parents,'operations':self.operations,'manifest_sha256':p.acl.sha(manifest),'root_file_id':self.root.stat().st_ino})

    def path(self,role):
        require(role in BASELINE|DELTA,'UNOWNED_ROLE')
        path=self.root/role
        require(path.is_relative_to(self.root),'MUTATION_SCOPE');p.no_reparse(path.parent)
        if path.exists():p.no_reparse(path)
        return path

    def restore_metadata(self,path,original):
        require(path.absolute().is_relative_to(self.root),'METADATA_SCOPE')
        p.file_times(path,original['file_times'])
        p.acl.kernel.SetFileAttributesW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32]
        require(p.acl.kernel.SetFileAttributesW(str(path),original['metadata']['attributes']),'RESTORE_ATTRIBUTES')

    def guard(self,ignore_stage=None):
        for role,original in self.parents.items():
            require(p.same_security(p.snap(self.root/role),original),'PARENT_SECURITY_CHANGED')
        seen={f.relative_to(self.root).as_posix():p.snap(f) for role in self.manifest['roots'] for f in (self.root/role).rglob('*') if f.is_file()}
        if ignore_stage:
            role,expected=ignore_stage;require(seen.pop(role,None)==expected,'STAGE_CHANGED')
        require(seen==self.expected,'COHORT_OR_CONTENT_SECURITY_METADATA_CHANGED')

    def persist(self):
        journal=self.root/'journal.private.json';temp=self.root/('journal-'+uuid.uuid4().hex+'.tmp')
        p.write(temp,self.records);os.replace(temp,journal)

    def replace(self,role,restore=False,crash_after_os=False):
        require(role in self.operations,'NOT_PAYLOAD_DELTA')
        self.guard();path=self.path(role);before=self.expected.get(role)
        source=self.private/('backup' if restore else 'candidate')/role
        raw=source.read_bytes();want=self.baseline[role]['sha256'] if restore else self.manifest['source'][role]['sha256']
        require(sha(raw)==want,'BACKUP_OR_CANDIDATE_SHA_CHANGED')
        stage=path.parent/('.p03-stage-'+uuid.uuid4().hex)
        require(stage.parent==path.parent and not stage.exists(),'SAME_PARENT_NEW_STAGE')
        p.bytes_copy(raw,stage)
        template=before or self.manifest['installed'][role.split('/')[0]][next(iter(self.manifest['installed'][role.split('/')[0]]))]
        staged=p.snap(stage)
        require(p.same_security(staged,template),'PRIVATE_ACL_STAGE_MISMATCH')
        require(stage.stat().st_dev==path.parent.stat().st_dev,'STAGE_NOT_SAME_VOLUME')
        self.guard((stage.relative_to(self.root).as_posix(),staged))
        entry={'role':role,'phase':'INTENT','old_sha':before['sha256'] if before else None,'new_sha':want,'new_file':before is None,
               'stage_sha256':staged['sha256'],'stage_file_id':stage.stat().st_ino,'stage_snapshot':staged,'before_snapshot':before}
        self.records.append(entry);self.persist()
        if before:p.acl.replace_file(path,stage)
        else:
            require(not path.exists(),'CREATE_TARGET_APPEARED')
            # On Windows rename fails if a concurrent target exists. Never overwrite a new-file collision.
            os.rename(stage,path);self.new.add(role)
        if crash_after_os=='fatal':os._exit(87)
        observed=p.snap(path)
        require(observed['sha256']==want and p.same_security(observed,template),'AFTER_SHA_OR_SECURITY')
        if before:
            require(observed['file_times']['creation']==before['file_times']['creation'],'CREATION_CHANGED')
            require(observed['metadata']['attributes']==before['metadata']['attributes'],'ATTRIBUTES_CHANGED')
        entry['observed']=observed;entry['file_id']=path.stat().st_ino
        self.expected[role]=observed
        if crash_after_os:
            # Durable journal intentionally remains INTENT; caller must observe, not replay.
            raise OSError('INJECTED_CRASH_AFTER_OS_SUCCESS')
        if restore:self.restore_metadata(path,self.baseline[role]);observed=p.snap(path);self.expected[role]=observed;entry['observed']=observed
        entry['phase']='VERIFIED';self.persist();self.guard()
        return observed

    def apply(self,fail_before_domain=None,fail_after_count=None,crash_at=None,fatal_crash=False):
        require(not self.recovery_only,'RECOVERY_CANNOT_REPLAY_APPLY')
        count=0
        for role in self.operations:
            domain=role.split('/')[0]
            if fail_before_domain==domain:raise OSError('INJECTED_BEFORE_'+domain)
            if fail_after_count==count:raise OSError('INJECTED_PARTIAL_STOP')
            self.replace(role,crash_after_os=('fatal' if fatal_crash else True) if crash_at==count else False);count+=1

    @classmethod
    def recover(cls,workspace,root,manifest):
        workspace,manifest,m=validated(workspace,manifest)
        root=Path(root);require('..' not in root.parts,'LEXICAL_TRAVERSAL');root=root.absolute()
        allowed=workspace/'work/p03-primary-preflight/scratch'
        require(root.is_relative_to(allowed) and root!=allowed,'RECOVERY_SCOPE');p.no_reparse(root)
        initial=read(root/'initial-state.private.json')
        require(initial['manifest_sha256']==p.acl.sha(manifest) and root.stat().st_ino==initial['root_file_id'],'RECOVERY_MANIFEST_OR_ROOT_CHANGED')
        obj=cls.__new__(cls);obj.allowed=allowed;obj.root=root;obj.manifest=m;obj.private=manifest.parent
        obj.operations=initial['operations'];require(obj.operations==list(m['source']),'RECOVERY_OPERATION_ALLOWLIST')
        obj.baseline=initial['baseline'];obj.parents=initial['parents'];obj.expected=dict(obj.baseline);obj.records=read(root/'journal.private.json');obj.new=set();obj.recovery_only=True;obj.stage_dacl_alignments=0
        require(obj.baseline=={r+'/'+n:s for r,items in m['installed'].items() for n,s in items.items()} and set(obj.parents)==PARENTS,'RECOVERY_HEADER_ALLOWLIST')
        for entry in obj.records:
            role=entry['role'];require(role in DELTA,'RECOVERY_JOURNAL_ROLE')
            if entry['phase']=='VERIFIED':obj.expected[role]=entry['observed']
            elif entry['phase']=='INTENT':
                path=obj.path(role);actual=p.snap(path) if path.exists() else None;before=entry['before_snapshot']
                if actual==before:continue
                expected=json.loads(json.dumps(entry['stage_snapshot']))
                if before:
                    expected['file_times']['creation']=before['file_times']['creation']
                    expected['metadata']['birthtime_ns']=before['metadata']['birthtime_ns']
                require(actual==expected and path.stat().st_ino==entry['stage_file_id'],'UNCERTAIN_OS_STATE_NOT_OWNED_CANDIDATE')
                obj.expected[role]=actual;entry['observed']=actual;entry['file_id']=path.stat().st_ino;entry['reconciled_after_process_exit']=True
            else:raise p.acl.GuardError('UNSUPPORTED_PARTIAL_ROLLBACK_JOURNAL_HOLD')
            if entry['new_file']:obj.new.add(role)
        obj.guard();return obj

    def rollback(self):
        self.guard()
        for role in reversed(self.operations):
            path=self.path(role);current=self.expected.get(role);original=self.baseline.get(role)
            if original:
                if current==original:continue
                require(current is not None and current['sha256']==self.manifest['source'][role]['sha256'],'ROLLBACK_FOREIGN_BYTES')
                self.replace(role,restore=True)
            elif current is not None:
                require(role in self.new and current['sha256']==self.manifest['source'][role]['sha256'],'NEW_FILE_OWNERSHIP')
                record=next(r for r in reversed(self.records) if r['role']==role and not r.get('removed'))
                require(path.stat().st_ino==record['file_id'] and p.snap(path)==current,'NEW_FILE_IDENTITY_OR_SECURITY_CHANGED')
                self.records.append({'role':role,'phase':'REMOVE_NEW_INTENT'});self.persist()
                path.unlink();self.expected.pop(role);self.records[-1]['phase']='REMOVED';self.persist()
                self.guard()
        require(self.expected==self.baseline,'ROLLBACK_NOT_EXACT');self.guard()

def rejected(fn):
    try:fn()
    except p.acl.GuardError:return True
    raise AssertionError('EXPECTED_GUARD_NOT_TRIGGERED')

def run(workspace,manifest,out,foreign_fixture=None):
    workspace,manifest,m=validated(workspace,manifest);out=output_path(workspace,out)
    base=workspace/'work/p03-primary-preflight/scratch'/('run-'+uuid.uuid4().hex)
    ancestor=base
    while not ancestor.exists():ancestor=ancestor.parent
    p.no_reparse(ancestor);base.mkdir(parents=True,exist_ok=True)
    results={};counter=0
    def fresh(label):
        nonlocal counter
        counter+=1;return Scratch(workspace,base/(str(counter)+'-'+label),manifest)
    s=fresh('roundtrip');s.apply();require(len(s.expected)==46,'AFTER_COHORT_COUNT');s.rollback()
    actual_parent_witness=s.parent_witness;actual_stage_dacl_alignments=s.stage_dacl_alignments
    results['full_17_forward_reverse_roundtrip_original40_six_absences']='PASS'
    # A real child process exits after the filesystem swap, before writing VERIFIED.
    crash_root=base/'child-process-crash'
    proc=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--workspace',str(workspace),'--manifest',str(manifest),'--crash-root',str(crash_root)],capture_output=True)
    require(proc.returncode==87,'CHILD_DID_NOT_CRASH_AT_BOUNDARY')
    durable=read(crash_root/'journal.private.json');require(durable[-1]['phase']=='INTENT' and 'observed' not in durable[-1],'CRASH_JOURNAL_NOT_INTENT')
    recovered=Scratch.recover(workspace,crash_root,manifest);require(recovered.records[-1].get('reconciled_after_process_exit'),'PROCESS_CRASH_NOT_RECONCILED')
    rejected(recovered.apply);recovered.rollback();results['actual_process_crash_durable_INTENT_fresh_reconcile_no_replay_then_rollback']='PASS'
    for label,kwargs in [('first-domain',{'fail_before_domain':'EXTENSION'}),('second-domain',{'fail_before_domain':'MAYA_USER_SCRIPTS'}),('partial-second',{'fail_after_count':15}),('uncertain-OS-success',{'crash_at':0})]:
        s=fresh(label)
        try:s.apply(**kwargs)
        except OSError:pass
        else:raise AssertionError('FAULT_NOT_INJECTED')
        stopped={role:p.snap(s.path(role)) for role in s.expected};s.guard()
        require(stopped==s.expected,'AUTO_RETRY_OR_ROLLBACK_DETECTED')
        if label=='uncertain-OS-success':require(s.records[-1]['phase']=='INTENT' and s.records[-1]['observed']['sha256']==s.manifest['source'][s.operations[0]]['sha256'],'INTENT_RECONCILIATION')
        s.rollback();results[label+'_stop_observe_then_explicit_guarded_rollback']='PASS'
    s=fresh('foreign-bytes');role=s.operations[0];s.path(role).write_bytes(b'FOREIGN_TARGET');observed=p.snap(s.path(role));rejected(s.apply);require(p.snap(s.path(role))==observed,'FOREIGN_BYTES_OVERWRITTEN');results['foreign_target_bytes']='PASS'
    s=fresh('foreign-acl');role=s.operations[0]
    p.acl._set_dacl(s.path(role),'D:P(A;;FA;;;SY)(A;;FA;;;'+p.snap(s.root)['owner']+')',True)
    observed=p.snap(s.path(role));rejected(s.apply);require(p.snap(s.path(role))==observed,'FOREIGN_ACL_OVERWRITTEN');results['foreign_target_ACL']='PASS'
    s=fresh('parent-acl');parent=s.root/'EXTENSION';p.acl._set_dacl(parent,'D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;'+p.snap(s.root)['owner']+')',True)
    observed=p.snap(parent);rejected(s.apply);require(p.same_security(p.snap(parent),observed),'FOREIGN_PARENT_OVERWRITTEN');results['foreign_parent_ACL']='PASS'
    s=fresh('new-collision');new=next(x for x in s.operations if s.manifest['source'][x]['status']=='A');s.path(new).write_bytes(b'FOREIGN_NEW_FILE');observed=p.snap(s.path(new));rejected(s.apply);require(p.snap(s.path(new))==observed,'NEW_COLLISION_OVERWRITTEN');results['new_file_collision']='PASS'
    for label,change in [('new-foreign-bytes',lambda s,n:s.path(n).write_bytes(b'FOREIGN_AFTER_CREATE')),
        ('new-foreign-ACL',lambda s,n:p.acl._set_dacl(s.path(n),'D:P(A;;FA;;;SY)(A;;FA;;;'+p.snap(s.root)['owner']+')',True))]:
        s=fresh(label);s.apply();new=next(x for x in s.operations if s.manifest['source'][x]['status']=='A');change(s,new);observed=p.snap(s.path(new));rejected(s.rollback);require(p.snap(s.path(new))==observed,'FOREIGN_NEW_FILE_REMOVED');results[label+'_no_cleanup']='PASS'
    s=fresh('owner-mismatch');role=s.operations[0];original=s.expected[role];s.expected[role]={**original,'owner':'S-1-5-18' if original['owner']!='S-1-5-18' else 'S-1-5-32-545'}
    observed=p.snap(s.path(role));rejected(s.apply);require(p.snap(s.path(role))==observed,'OWNER_MISMATCH_MUTATED');results['different_expected_owner_no_owner_setter']='PASS'
    if foreign_fixture:
        fixture=p.no_reparse(Path(foreign_fixture).absolute())
        require(fixture.parent==workspace/'work/p03-primary-preflight','FOREIGN_OWNER_FIXTURE_SCOPE')
        s=fresh('actual-owner-mismatch');role=s.operations[0];dest=s.path(role);foreign=p.snap(fixture)
        require(foreign['owner']!=s.baseline[role]['owner'],'FOREIGN_FIXTURE_SAME_OWNER')
        link=dest.parent/('foreign-link-'+uuid.uuid4().hex);os.link(fixture,link);os.replace(link,dest)
        observed=p.snap(dest);rejected(s.apply);require(p.snap(dest)==observed,'ACTUAL_FOREIGN_OWNER_OVERWRITTEN');results['actual_different_owner_hardlink_no_owner_setter']='PASS'
    # Demonstrate the historical restricted-private stage trap only on copies.
    s=fresh('private-stage');role=s.operations[0];dest=s.path(role);stage=s.root/'private-stage';stage.write_bytes(b'candidate')
    p.acl._set_dacl(stage,'D:P(A;;FA;;;SY)(A;;FA;;;'+p.snap(s.root)['owner']+')',True)
    rejected(lambda:require(p.same_security(p.snap(stage),s.expected[role]),'PRIVATE_STAGE_SECURITY_REJECTED'));results['P01_private_stage_ACL_regression_rejected']='PASS'
    for bad in [Path(workspace)/'work/p03-primary-preflight/scratch/../outside',Path(read(manifest)['roots']['EXTENSION'])/'bad-test',Path(workspace)/'work/not-p03/scratch']:
        require(not bad.exists(),'NEGATIVE_PATH_EXISTS')
        rejected(lambda:Scratch(workspace,bad,manifest));require(not bad.exists(),'NEGATIVE_PATH_CREATED')
    results['out_of_scope_and_lexical_traversal_before_mutation']='PASS'
    bad_workspace=workspace/'work/p03-primary-preflight/invalid-workspace'
    rejected(lambda:run(bad_workspace,manifest,out));require(not bad_workspace.exists(),'BAD_WORKSPACE_CREATED')
    for invalid_out in [Path(m['roots']['EXTENSION'])/'p03-forbidden.json',workspace/'work/p03-primary-preflight/invalid-output.json']:
        require(not invalid_out.exists(),'NEGATIVE_OUTPUT_EXISTS');rejected(lambda:run(workspace,manifest,invalid_out));require(not invalid_out.exists(),'BAD_OUTPUT_CREATED')
    results['bad_workspace_and_output_rejected_before_mkdir']='PASS'
    private_parent=manifest.parent.parent
    for label,tamper in [('delta-traversal',lambda d:d['source'].__setitem__('EXTENSION/../../escape',d['source'].pop(next(iter(d['source']))))),
                         ('baseline-traversal',lambda d:d['installed']['EXTENSION'].__setitem__('../escape',d['installed']['EXTENSION'].pop('background.js'))),
                         ('installed-overlap',lambda d:d['roots'].__setitem__('EXTENSION',str(workspace/'extension')))]:
        clone=private_parent/('negative-'+uuid.uuid4().hex);clone.mkdir();p.acl.restrict_private_directory(clone,p.snap(clone)['owner'])
        doc=read(manifest);tamper(doc);p.write(clone/'manifest.private.json',doc)
        forbidden=base/label;rejected(lambda:Scratch(workspace,forbidden,clone/'manifest.private.json'));require(not forbidden.exists(),'MALFORMED_MANIFEST_CREATED_SCRATCH')
    results['manifest_path_allowlist_and_installed_overlap_before_mkdir']='PASS'
    clone=private_parent/('negative-backup-'+uuid.uuid4().hex);clone.mkdir();p.acl.restrict_private_directory(clone,p.snap(clone)['owner'])
    shutil.copytree(manifest.parent/'backup',clone/'backup');shutil.copytree(manifest.parent/'candidate',clone/'candidate');p.write(clone/'manifest.private.json',m)
    backup=clone/'backup/EXTENSION/background.js';saved=backup.read_bytes();backup.write_bytes(b'TAMPERED_BACKUP')
    forbidden=base/'bad-backup';rejected(lambda:Scratch(workspace,forbidden,clone/'manifest.private.json'));require(not forbidden.exists(),'BAD_BACKUP_CREATED_TARGETS')
    backup.unlink();rejected(lambda:Scratch(workspace,forbidden,clone/'manifest.private.json'));require(not forbidden.exists(),'MISSING_BACKUP_CREATED_TARGETS');p.bytes_copy(saved,backup)
    candidate=clone/'candidate/EXTENSION/background.js';candidate.write_bytes(b'TAMPERED_CANDIDATE')
    rejected(lambda:Scratch(workspace,forbidden,clone/'manifest.private.json'));require(not forbidden.exists(),'BAD_CANDIDATE_CREATED_TARGETS')
    results['tampered_missing_backup_and_candidate_before_mkdir']='PASS'
    result={'status':'PASS','cases':results,'case_count':len(results),'cohort':{'logical':17,'extension':13,'Maya_authoritative':4,'new_extension_files':6,'baseline_files':40,'post_update_files':46},
        'installed_writes':0,'production_apply_entry':'ABSENT','automatic_retries':0,'owner_group_setters':0,
        'metadata_roundtrip':'raw SHA,SDDL,owner/group/control,Win32 creation/mtime,attributes; original absences restored',
        'actual_parent_inheritance_witness':actual_parent_witness,'full_roundtrip_exact_owned_stage_DACL_copies':actual_stage_dacl_alignments,
        'stage_DACL_API_mask':None,'installed_DACL_setter_calls':0,'inheritance_or_protection_toggle_on_stage':False,
        'scope':'scratch only; quiescence and two-domain activation barriers are future owner-approved actions'}
    p.write(out,result);print(json.dumps(result))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--workspace',required=True);parser.add_argument('--manifest',required=True);parser.add_argument('--out');parser.add_argument('--crash-root');parser.add_argument('--foreign-owner-fixture')
    args=parser.parse_args()
    if args.crash_root:
        s=Scratch(args.workspace,args.crash_root,args.manifest);s.apply(crash_at=0,fatal_crash=True)
    else:run(args.workspace,args.manifest,args.out,args.foreign_owner_fixture)
