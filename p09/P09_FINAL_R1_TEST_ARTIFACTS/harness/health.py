import json,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parent;QA=ROOT.parent/'final/private/live-qa';RUN=QA/'r1/cold-b'
pair=json.loads((QA/'local/MeshScout/config/pair.json').read_text('utf-8'))
checks=[]
for label,origin,key,expected in [('authorized',pair['origin'],pair['token'],200),('bad-token',pair['origin'],'invalid',403),('website-origin','http://127.0.0.1',pair['token'],403)]:
    request=Request('http://127.0.0.1:17556/v1/health',method='POST',headers={'Origin':origin,'Authorization':'Bearer '+key})
    try:
        with urlopen(request,timeout=5) as response:status=response.status
    except HTTPError as error:status=error.code
    assert status==expected,(label,status)
    checks.append({'case':label,'status':status,'expected':expected})
out={'time':time.time(),'pid':json.loads((RUN/'heartbeat.json').read_text('utf-8'))['pid'],'checks':checks}
(RUN/'health.json').write_text(json.dumps(out,indent=2),encoding='utf-8');print(json.dumps(out))
