"""Read-only independent prepared-package audit. Never prepare/apply/rollback."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

P04=Path(__file__).resolve().parents[1]
REPO=P04.parent
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def audit(package,expected):
    manifest=package/'deployment.json';assert sha(manifest)==expected
    m=json.loads(manifest.read_bytes());stage=Path(m['stage_root']);backup=Path(m['backup_root']);roots={k:Path(v) for k,v in m['roots'].items()};rows=m['files']
    assert len(rows)==193 and sum(r['old_sha256'] is not None for r in rows)==3
    assert all(sha(stage/r['source'])==r['new_sha256'] for r in rows)
    for row in rows:
        target=roots[row['root']]/row['relative']
        assert (not target.exists()) if row['old_sha256'] is None else sha(target)==row['old_sha256']
    prepared=json.loads((backup/'prepared.json').read_bytes())
    assert prepared==dict(manifest_sha256=expected,status='PREPARED',files=[dict(index=i,old_sha256=r['old_sha256'],new_sha256=r['new_sha256']) for i,r in enumerate(rows)])
    assert not (backup/'journal.json').exists()
    for i,row in enumerate(rows):
        if row['old_sha256'] is not None:assert sha(backup/(str(i)+'.original'))==sha(backup/(str(i)+'.restore-rehearsal'))==row['old_sha256']
    inventory=lambda root:{p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
    baseline=inventory(package/'baseline-extension');actual=inventory(roots['extension']);after=inventory(stage/'extension')
    metadata=json.loads((stage/'extension/P04_Overlay.json').read_bytes());after.pop('P04_Overlay.json')
    assert baseline==actual and len(actual)==44 and len(after)==47
    assert metadata['original_files']==baseline and metadata['overlay_files']==after
    changes={name for name,p in after.items() if actual.get(name)!=p}
    assert changes=={r['relative'] for r in rows if r['root']=='extension'}
    assert sum(name in actual for name in changes)==3 and sum(name not in actual for name in changes)==3
    assert sum(after.get(name)==p for name,p in actual.items())==41
    raw=(stage/'runtime/operator.json').read_bytes();cfg=json.loads(raw)
    assert cfg['mode']=='PRIMARY_PROFILE' and cfg['receiver_port']==17556 and cfg['forge_port']==17557
    assert Path(cfg['runtime_root'])==roots['runtime']/'p04' and Path(cfg['release_root'])==roots['runtime']/'rc02' and Path(cfg['forge_config'])==roots['runtime']/'host.json'
    assert Path(cfg['scripts_root'])==roots['maya_scripts'] and Path(cfg['output_root'])==roots['diagnostics'] and Path(cfg['jobs_root'])==roots['diagnostics']/'jobs'
    assert all(sha(stage/'runtime/p04'/name)==sha(P04/name)==pin for name,pin in cfg['runtime_code'].items())
    sys.path[:0]=[str(REPO),str(P04)]
    from p04.operator_host import config,prepare
    from p04.operator_host.deploy import Transaction
    assert set(cfg)==config.FIELDS and set(cfg['runtime_code'])==config.RUNTIME_FILES and len(config.RUNTIME_FILES)==14
    assert {name:sha(Path(cfg['scripts_root'])/name) for name in cfg['receiver_code']}==cfg['receiver_code']
    normalized={name:hashlib.sha256((Path(cfg['scripts_root'])/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for name in cfg['receiver_code']}
    assert normalized==config.RECEIVER_COHORTS[cfg['receiver_cohort']]
    assert sha(cfg['pair_path'])==cfg['pair_sha256'] and sha(stage/'runtime/host.json')==cfg['forge_config_sha256']
    for name in ['python','mayapy','maya_exe','blender']:assert sha(cfg[name])==cfg[name+'_sha256']
    rc=stage/'runtime/rc02';rc_manifest=json.loads((rc/'RC02_Manifest.json').read_bytes());rc_actual=inventory(rc)
    assert sha(rc/'RC02_Manifest.json')=='c25b5de27ffe1afabd8b434b196150422381504667c8e01aa069aa31130edcac'
    assert set(rc_actual)==set(rc_manifest['files'])|{'RC02_Manifest.json'} and len(rc_actual)==167
    assert all(rc_actual[name]==pin for name,pin in rc_manifest['files'].items())
    rendered=prepare.render(roots['runtime']/'operator.json',hashlib.sha256(raw).hexdigest(),Path(cfg['runtime_root']),cfg['runtime_code'],config_bytes=raw)
    assert rendered['mesh_scout_forge_p04.py']==(stage/'maya_scripts/mesh_scout_forge_p04.py').read_bytes()
    assert rendered['shelf_MeshScout_FORGE.mel']==(stage/'maya_shelves/shelf_MeshScout_FORGE.mel').read_bytes()
    Transaction(manifest,expected).baseline()
    return dict(schema='p04-independent-prepared-deployment-audit/v1',status='PREPARED_NOT_INSTALLED',manifest_sha256=expected,file_count=193,all_stage_sha256_verified=True,all_current_target_baselines_verified=True,counts=dict(Counter(r['root'] for r in rows)),old_replacements=3,new_files=190,backup_originals_and_restore_rehearsals_verified=3,prepared_record_exact=True,apply_journal_absent=True,extension_baseline_files=44,extension_staged_product_files=47,extension_nondeployed_metadata=['P04_Overlay.json'],extension_replaced=3,extension_new=3,extension_unchanged_neighbors=41,source_cohort_matches_current=True,p04_runtime_files=14,p03_receiver_cohort=cfg['receiver_cohort'],p03_actual_and_normalized_approved_pins_match=True,existing_pair_sha_unchanged=True,all_four_executable_hashes_match=True,frozen_rc02_files=167,frozen_rc02_exact_inventory_and_manifest_verified=True,entry_and_shelf_reproduced_exactly_from_pinned_config=True,production_mode_and_fixed_ports_verified=True,reviewer_primary_writes=False,reviewer_apps_reloaded=False)

if __name__=='__main__':
    result=audit(Path(sys.argv[1]).resolve(),sys.argv[2]);text=json.dumps(result,indent=2)+'\n'
    if len(sys.argv)>3:Path(sys.argv[3]).write_text(text,encoding='utf8')
    print(text)
