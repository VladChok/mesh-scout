"""Independently read completed real-browser/native files; never drive a browser."""
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

P04=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def audit(attempt):
    release=P04.parents[1]/'rc02-verified'
    sys.path[:0]=[str(P04),str(release/'maya-toolkit/scripts'),str(release/'mesh-scout/p09/payload/maya')]
    from pins import verify_release
    from adapter import terminal
    from summary import from_reports
    from maya_toolkit.forge import store
    from maya_toolkit.visual_inspector.analysis import open_package
    verify_release(release)
    report=json.loads((attempt/'report.json').read_bytes());work=Path((attempt/'private-root.txt').read_text())
    host=json.loads((work/'host.json').read_bytes());host_pin=sha(work/'host.json')
    assert report['status']=='PASS' and report['receipt_or_terminal_state_injected'] is False
    assert len(report['cases'])==len(report['native']['jobs'])==2
    cases=[]
    for case in report['cases']:
        jid=re.search(r'Job: ([0-9a-f-]{36})',case['binding'])[1]
        entry=next(row for row in report['native']['jobs'] if row['job_uuid']==jid)
        result=entry['forge'];original=work/'originals'/jid
        assert sha(original/'receipt.json')==entry['receipt_sha256']==result['receipt_sha256']
        assert sha(original/'payload.glb')==entry['source_sha256']==result['source_glb_sha256']
        assert entry['source_sha256'] in case['binding'] and entry['receipt_sha256'] in case['binding']
        receipt=json.loads((original/'receipt.json').read_bytes())
        mode,status=terminal(receipt)
        assert mode==('clean' if case['mode']=='clean' else 'raw_preserve')
        assert receipt['review_provenance']==result['selected']
        assert receipt['review_provenance']['session_id']==result['session_id']
        raw=(original/'payload.glb').read_bytes();length=struct.unpack_from('<I',raw,12)[0]
        document=json.loads(raw[20:20+length]);assert 'extras' not in document['asset']
        assert set(document['scenes'][0]['extras'])=={'source','capturedAt','offset'}
        assert document['scenes'][0]['extras']['offset'] is None
        job=Path(host['jobs'])/result['forge_job_id'];state=json.loads((job/'state.json').read_bytes())
        assert state['profile']=='INSPECT_ONLY' and state['status']=='DIAGNOSTIC_VERIFIED'
        assert Path(state['source'])==original/'payload.glb' and state['source_sha256']==state['requested_pin']==entry['source_sha256']
        assert state['host_config_sha256']==host_pin
        store.check(job,state)
        diagnostic=job/state['artifacts']['diagnostic'];inspection=job/state['artifacts']['inspection'];visual=job/state['artifacts']['visual']
        record=json.loads(diagnostic.read_bytes());inspection_doc=json.loads(inspection.read_bytes());package,images=open_package(visual,project_diagnostic=True)
        assert sha(diagnostic)==result['diagnostic_sha256']
        assert sha(inspection)==result['inspection_sha256']==record['report_sha256']
        assert sha(visual/'Package.json')==result['manifest_sha256']==record['manifest_sha256']
        assert package['package_id']==record['package_id']==inspection_doc['visual_package']['package_id']
        assert record['source_sha256']==package['inputs']['project_source']==inspection_doc['inputs']['project_source']==entry['source_sha256']
        assert record['converted_fbx_sha256']==package['inputs']['model']==inspection_doc['inputs']['model']
        assert len(images)==result['images']==31 and record['actions']==record['eligible_repairs']==[]
        assert result['asset_acceptance']==result['topology_acceptance']==result['artistic_acceptance']=='NOT_VERIFIED'
        proof=dict(source_sha256=entry['source_sha256'],diagnostic=str(diagnostic),inspection=str(inspection),**{key:result[key] for key in ('diagnostic_sha256','inspection_sha256','manifest_sha256')})
        projected=from_reports(proof);assert projected==result['summary']
        text=case['summary'];technical=case.get('proof','')+'\n'+text
        for key,label in [('vertices','Вершины'),('triangles','Треугольники'),('texture_count','Текстуры')]:
            assert re.search(label+r': (\d+)',text)[1]==str(projected['source'][key])
        for key,label in [('world_corner_error_cm','Ошибка world corners, см'),('max_uv_error','Максимальная ошибка UV'),('min_normal_dot','Минимальный dot нормалей')]:
            assert float(re.search(label+r': ([0-9.eE+\-]+)',text)[1])==projected['comparison'][key]
        assert re.search(r'Замечания сканирования: (\d+)',text)[1]==str(projected['issues']['count'])
        assert all(code in text for code in projected['issues']['codes'])
        assert all(result[key] in technical for key in ('diagnostic_sha256','inspection_sha256','manifest_sha256'))
        reader=json.loads((job/state['artifacts']['material_readback']).read_bytes())['data']
        assert reader['source_sha256']==entry['source_sha256'] and reader['producer_pid']!=reader['reader_pid']
        cases.append(dict(mode=case['mode'],job_uuid=jid,source_sha256=entry['source_sha256'],receipt_sha256=entry['receipt_sha256'],images=31,all_state_pins_and_pngs_verified=True,returned_summary_matches_actual_reports=True,displayed_counts_metrics_issues_and_hashes_verified=True,summary=projected,producer_metadata_profile='p04-scene-provenance/v1',asset_acceptance='NOT_VERIFIED'))
    return dict(schema='p04-independent-browser-artifact-audit/v1',attempt=attempt.name,report_sha256=sha(attempt/'report.json'),cases=cases,reviewer_launched_browser=False,reviewer_launched_native=False,scene_preservation='HARNESS_ASSERTION_NOT_INDEPENDENT_LIVE_OBSERVATION',primary_installation='NOT_AUTHORIZED')

if __name__=='__main__':
    text=json.dumps(audit(Path(sys.argv[1]).resolve()),indent=2)+'\n'
    if len(sys.argv)>2:Path(sys.argv[2]).write_text(text,encoding='utf8')
    print(text)
