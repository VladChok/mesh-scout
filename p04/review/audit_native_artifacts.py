"""Read-only independent audit of a completed native attempt, never invokes DCC."""
import hashlib
import json
from pathlib import Path
import sys

P04=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def audit(attempt):
    release=P04.parents[1]/'rc02-verified'
    sys.path[:0]=[str(P04),str(release/'maya-toolkit/scripts'),str(release/'mesh-scout/p09/payload/maya')]
    from pins import verify_release
    from adapter import terminal
    from summary import from_reports
    from maya_toolkit.forge import store
    from maya_toolkit.visual_inspector.analysis import open_package
    verify_release(release)
    report=json.loads((attempt/'native-result.json').read_bytes())
    work=Path((attempt/'private-root.txt').read_text(encoding='utf8'))
    host=json.loads((work/'host.json').read_bytes())
    expected=json.loads((attempt/'pins.json').read_bytes())
    assert sha(work/'host.json')==expected['host_config_sha256']
    assert report['maya_api']==20260300 and len(report['cases'])==4
    assert report['scope']=='OWNED_FIXTURE_NEW_STANDALONE_NO_BROWSER_NO_LISTENER'
    cases=[]
    for case in report['cases']:
        root=work/'originals'/case['receiver_job_uuid']
        receipt=json.loads((root/'receipt.json').read_bytes())
        assert sha(root/'payload.glb')==case['source_sha256']
        assert sha(root/'receipt.json')==case['receipt_sha256']
        assert terminal(receipt)[1]==case['actual_import_status']
        assert receipt['review_provenance']['session_id']==case['session_id']
        assert receipt['payload_sha256']==case['source_sha256']
        result=case['forge']
        assert result['receipt_sha256']==case['receipt_sha256'] and result['source_glb_sha256']==case['source_sha256']
        observation=dict(case=case['case'],source_sha256=case['source_sha256'],receipt_sha256=case['receipt_sha256'],import_status=case['actual_import_status'],import_result=case['import_result'],status=result['status'])
        if result['status']=='PASS':
            job=Path(host['jobs'])/result['forge_job_id']
            state=json.loads((job/'state.json').read_bytes())
            assert state['profile']=='INSPECT_ONLY' and state['status']=='DIAGNOSTIC_VERIFIED'
            assert Path(state['source'])==root/'payload.glb'
            assert state['source_sha256']==state['requested_pin']==case['source_sha256']
            assert state['host_config_sha256']==expected['host_config_sha256']
            store.check(job,state)
            diagnostic=job/state['artifacts']['diagnostic'];inspection=job/state['artifacts']['inspection'];visual=job/state['artifacts']['visual']
            record=json.loads(diagnostic.read_bytes());report_data=json.loads(inspection.read_bytes())
            package,images=open_package(visual,project_diagnostic=True)
            assert sha(diagnostic)==result['diagnostic_sha256']
            assert sha(inspection)==result['inspection_sha256']==record['report_sha256']
            assert sha(visual/'Package.json')==result['manifest_sha256']==record['manifest_sha256']
            assert package['package_id']==record['package_id']==report_data['visual_package']['package_id']
            assert report_data['inputs']['project_source']==package['inputs']['project_source']==record['source_sha256']==case['source_sha256']
            assert record['converted_fbx_sha256']==report_data['inputs']['model']==package['inputs']['model']
            assert len(images)==31==result['images']
            assert record['actions']==[] and record['eligible_repairs']==[] and record['asset_acceptance']=='NOT_VERIFIED'
            assert result['asset_acceptance']==result['topology_acceptance']=='NOT_VERIFIED'
            native=job/state['artifacts']['material_readback']
            reader=json.loads(native.read_bytes())['data']
            assert reader['source_sha256']==case['source_sha256']
            assert reader['producer_pid']!=reader['reader_pid']
            assert reader['status']=='VERIFIED_THIS_PROCESS'
            observation.update(images=len(images),manifest_sha256=result['manifest_sha256'],inspection_sha256=result['inspection_sha256'],diagnostic_sha256=result['diagnostic_sha256'],all_state_pins_verified=True,all_pngs_decoded=True,independent_native_reader=True,stale_hold_reason=result.get('reason'))
            if 'summary' in result:
                proof=dict(source_sha256=case['source_sha256'],diagnostic=str(diagnostic),inspection=str(inspection),**{key:result[key] for key in ('diagnostic_sha256','inspection_sha256','manifest_sha256')})
                projected=from_reports(proof)
                assert result['summary']==projected,'SUMMARY_NOT_ACTUAL_BOUND_REPORT_PROJECTION'
                observation.update(summary=projected,summary_matches_actual_bound_report=True)
        else:
            assert case['case'] in ('unsupported-multi-raw','missing-image-raw')
            observation.update(reason=result['reason'])
        cases.append(observation)
    return dict(schema='p04-independent-native-artifact-audit/v1',attempt=attempt.name,report_sha256=sha(attempt/'native-result.json'),cases=cases,
        browser_e2e='NOT_RUN',production='NOT_TOUCHED',scene_preservation='HARNESS_ASSERTION_NOT_INDEPENDENTLY_REOBSERVED',native_runs_by_reviewer=0)

if __name__=='__main__':
    text=json.dumps(audit(Path(sys.argv[1]).resolve()),indent=2)+'\n'
    if len(sys.argv)>2:Path(sys.argv[2]).write_text(text,encoding='utf8')
    print(text)
