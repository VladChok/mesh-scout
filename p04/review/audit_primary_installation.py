"""Independent read-only pre/post audit. Never deploy or control applications."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
P04 = REPO/'p04'
OUTPUT = P04/'evidence/primary'
PIN = 'fdebf1b18ac21a43d7bb1dfb67177d1915abde790e32951116cf9368c06b19fb'
COMMIT = 'a96c63a3ce6e3607e8116820e4697cc466a5fd90'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state(path):
    return sha(path) if path.is_file() else None


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in root.rglob('*') if p.is_file()}


def audit(mode):
    package = REPO.parent/'primary-ready-v4'
    manifest = package/'deployment.json'
    assert sha(manifest) == PIN
    cfg = json.loads(manifest.read_bytes())
    stage = Path(cfg['stage_root'])
    roots = {name: Path(value) for name, value in cfg['roots'].items()}
    operator = json.loads((stage/'runtime/operator.json').read_bytes())
    review = json.loads((P04/'review/OPERATOR_HOST_REVIEW.json').read_bytes())
    assert all(sha(REPO/name) == pin for name, pin in review['reviewed_source_sha256'].items())
    for name, pin in review['reviewed_source_sha256'].items():
        raw = subprocess.check_output(['git', '-c', 'safe.directory='+str(REPO), 'show', COMMIT+':'+name], cwd=REPO)
        assert hashlib.sha256(raw).hexdigest() == pin
    sys.path.insert(0, str(P04))
    from operator_host.deploy import security_descriptor
    originals = [row for row in cfg['files'] if row['old_sha256'] is not None]
    assert len(originals) == 3
    descriptors = {row['relative']: hashlib.sha256(security_descriptor(roots[row['root']]/row['relative'])).hexdigest()
                   for row in originals}
    profile = Path(operator['profile_root'])
    candidates = {
        'profile_scripts/userSetup.py': Path(operator['scripts_root'])/'userSetup.py',
        'profile_scripts/userSetup.mel': Path(operator['scripts_root'])/'userSetup.mel',
        'shared_maya_scripts/userSetup.py': profile.parent/'scripts/userSetup.py',
        'shared_maya_scripts/userSetup.mel': profile.parent/'scripts/userSetup.mel',
    }
    protected = {
        'p03_receiver_files': {name: sha(Path(operator['scripts_root'])/name) for name in operator['receiver_code']},
        'existing_pair_sha256': sha(Path(operator['pair_path'])),
        'user_setup_named_candidates': {name: state(path) for name, path in candidates.items()},
    }
    assert protected['p03_receiver_files'] == operator['receiver_code']
    assert protected['existing_pair_sha256'] == operator['pair_sha256']
    result = dict(
        schema='p04-independent-primary-file-audit/v1', phase=mode,
        deployment_manifest_sha256=PIN, published_commit=COMMIT,
        all19_reviewed_source_pins_match_commit_and_workspace=True,
        protected=protected, owner_group_dacl_descriptor_sha256=descriptors,
        reviewer_primary_writes=False, reviewer_apps_reloaded=False,
        reviewer_scene_operations=False, sacl_read_or_privilege_enabled=False,
    )
    if mode == 'pre':
        prepared = json.loads((P04/'review/production-preapply-audit.json').read_bytes())
        assert prepared['manifest_sha256'] == PIN and prepared['all_current_target_baselines_verified']
        result.update(status='PREAPPLY_VERIFIED', file_baseline_audit_sha256=sha(P04/'review/production-preapply-audit.json'),
                      baseline_scope='ALL193_AT_PREAPPLY_AUDIT_TIME', backup_restore_pairs_verified=3)
    else:
        before = json.loads((OUTPUT/'independent-preapply.json').read_bytes())
        assert protected == before['protected']
        assert descriptors == before['owner_group_dacl_descriptor_sha256']
        assert len(cfg['files']) == 193
        assert all(sha(roots[row['root']]/row['relative']) == row['new_sha256'] for row in cfg['files'])
        baseline = inventory(package/'baseline-extension')
        extension = inventory(roots['extension'])
        changed = {row['relative'] for row in cfg['files'] if row['root'] == 'extension'}
        assert len(baseline) == 44
        assert sum(extension.get(name) == pin for name, pin in baseline.items() if name not in changed) == 41
        journal = json.loads((Path(cfg['backup_root'])/'journal.json').read_bytes())
        assert journal == dict(manifest_sha256=PIN, status='INSTALLED', applied=list(range(193)))
        for i, row in enumerate(cfg['files']):
            if row['old_sha256'] is not None:
                assert sha(Path(cfg['backup_root'])/(str(i)+'.original')) == row['old_sha256']
                assert sha(Path(cfg['backup_root'])/(str(i)+'.restore-rehearsal')) == row['old_sha256']
        result.update(status='INSTALLED_FILES_ONLY_VERIFIED', installed_files=193,
                      extension_unchanged_neighbors=41, original_backup_restore_pairs=3,
                      installed_journal_complete=True, existing_target_owner_group_dacl_unchanged=True,
                      p03_pair_named_user_setup_unchanged=True,
                      live_primary_activation='NOT_OBSERVED_BY_THIS_FILE_AUDIT',
                      live_primary_inspect='NOT_OBSERVED_BY_THIS_FILE_AUDIT')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT/('independent-preapply.json' if mode == 'pre' else 'independent-postapply.json')
    output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print(json.dumps(dict(status=result['status'], record=output.name, sha256=sha(output))))


if __name__ == '__main__':
    assert sys.argv[1] in ('pre', 'post')
    audit(sys.argv[1])
