"""Read-only independent pre/post preview-compat package audit. No browser/DB."""
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
P04=REPO/'p04'
PACKAGE=REPO.parent/'preview-fix-v1'
PIN='a5441552562c32f33177f3c1b8bb9cba67783b2563ca332ee1677333446b54c4'
CHANGED={'background.js','direct-popup.js','recovery-machine-cohort.json','review-ui.js','review.html'}


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def inventory(root):return {p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}


def audit(mode):
    manifest=PACKAGE/'deployment.json'
    assert sha(manifest)==PIN
    m=json.loads(manifest.read_bytes());stage=Path(m['stage_root']);backup=Path(m['backup_root']);root=Path(m['roots']['extension'])
    assert set(m['roots'])=={'extension'} and len(m['files'])==5
    assert {r['relative'] for r in m['files']}==CHANGED
    assert all(r['root']=='extension' and r['old_sha256'] and sha(stage/r['source'])==r['new_sha256'] for r in m['files'])
    old=REPO.parent/'primary-ready-v4/stage/extension'
    original=inventory(old);original.pop('P04_Overlay.json')
    assert len(original)==47
    expected=original.copy();expected.update({r['relative']:r['new_sha256'] for r in m['files']})
    assert all(original[r['relative']]==r['old_sha256'] for r in m['files'])
    actual=inventory(root)
    assert actual==(original if mode=='pre' else expected)
    prepared=json.loads((backup/'prepared.json').read_bytes())
    assert prepared==dict(manifest_sha256=PIN,status='PREPARED',files=[dict(index=i,old_sha256=r['old_sha256'],new_sha256=r['new_sha256']) for i,r in enumerate(m['files'])])
    for i,row in enumerate(m['files']):
        assert sha(backup/(str(i)+'.original'))==row['old_sha256']
        assert sha(backup/(str(i)+'.restore-rehearsal'))==row['old_sha256']
    sys.path.insert(0,str(P04))
    from operator_host.deploy import Transaction,security_descriptor
    from qa.preview_compat import REQUIRED,ADDONS
    descriptors={r['relative']:hashlib.sha256(security_descriptor(root/r['relative'])).hexdigest() for r in m['files']}
    if mode=='pre':
        assert not (backup/'journal.json').exists()
        Transaction(manifest,PIN).baseline()
    else:
        pre=json.loads((HERE/'preview-fix-preaudit.json').read_bytes())
        assert descriptors==pre['owner_group_dacl_sha256']
        assert json.loads((backup/'journal.json').read_bytes())==dict(manifest_sha256=PIN,status='INSTALLED',applied=list(range(5)))
    cohort_path=stage/next(r['source'] for r in m['files'] if r['relative']=='recovery-machine-cohort.json')
    cohort=json.loads(cohort_path.read_bytes())
    assert len(cohort['extensionFiles'])==13 and set(cohort['extensionFiles'])==set(REQUIRED)
    assert all(expected[name]==pin for name,pin in cohort['extensionFiles'].items())
    assert sha(cohort_path)=='e641e15fa186e65830aff9798e8432820e71c528806d469a85e2692c7f1e0367'
    assert all(expected[name]==original[name] for name in ['recovery-core.js','recovery-machine.js','review-retirement.js','recovery-cohort.json'])
    assert all(actual[name]==pin for name,pin in ADDONS.items())
    v4=json.loads((REPO.parent/'primary-ready-v4/deployment.json').read_bytes())
    operator=json.loads((Path(v4['roots']['runtime'])/'operator.json').read_bytes())
    assert len(operator['runtime_code'])==14 and all(sha(Path(operator['runtime_root'])/n)==p for n,p in operator['runtime_code'].items())
    assert all(sha(Path(operator['scripts_root'])/n)==p for n,p in operator['receiver_code'].items())
    assert sha(Path(operator['pair_path']))==operator['pair_sha256']
    prior=json.loads((P04/'evidence/primary/independent-preapply.json').read_bytes())['protected']
    profile=Path(operator['profile_root'])
    candidates={'profile_scripts/userSetup.py':Path(operator['scripts_root'])/'userSetup.py',
                'profile_scripts/userSetup.mel':Path(operator['scripts_root'])/'userSetup.mel',
                'shared_maya_scripts/userSetup.py':profile.parent/'scripts/userSetup.py',
                'shared_maya_scripts/userSetup.mel':profile.parent/'scripts/userSetup.mel'}
    assert {n:sha(p) if p.is_file() else None for n,p in candidates.items()}==prior['user_setup_named_candidates']
    result=dict(schema='p04-independent-preview-fix-file-audit/v1',phase=mode,
                status='PREPARED_NOT_APPLIED' if mode=='pre' else 'INSTALLED_FILES_ONLY_VERIFIED',
                manifest_sha256=PIN,changed_files=sorted(CHANGED),replacements=5,new_files=0,deletions=0,
                installed_inventory_files=47,untouched_neighbors=42,backup_restore_pairs=5,
                all_stage_hashes_verified=True,current_destination_hashes_verified=True,
                closed13_cohort_sha256=sha(cohort_path),all_closed13_output_hashes_verified=True,
                core_machine_retirement_and_legacy_cohort_unchanged=True,inert_addon_hashes_unchanged=True,
                maya_runtime14_p03_pair_and_named_user_setup_unchanged=True,
                owner_group_dacl_sha256=descriptors,sacl_scope='NOT_AUDITED',
                owner_db_read=False,owner_db_integrity='NOT_VERIFIED',browser_used=False,
                live_services_touched=False,reviewer_primary_writes=False,
                reviewed_source_sha256={p.relative_to(REPO).as_posix():sha(p) for p in [P04/'build_overlay.py',P04/'qa/preview_compat.py',P04/'operator_host/deploy.py']})
    out=HERE/('preview-fix-preaudit.json' if mode=='pre' else 'preview-fix-postaudit.json')
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(status=result['status'],manifest_sha256=PIN,report=out.name,report_sha256=sha(out))))


if __name__=='__main__':
    assert sys.argv[1] in ('pre','post')
    audit(sys.argv[1])
