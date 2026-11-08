"""Retain only completed grants for the byte-verified pre-update generation."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parent
raw=(root/"baseline/recovery-machine-cohort.json").read_bytes()
digest=hashlib.sha256(raw).hexdigest()
assert digest=="e641e15fa186e65830aff9798e8432820e71c528806d469a85e2692c7f1e0367"
literal=json.dumps(raw.decode("utf-8"),ensure_ascii=True)
declaration=f"  const previousInstalledSHA='{digest}',previousInstalledText={literal};\n"
dest=root/"extension";dest.mkdir(exist_ok=True)
for name,needle,line in (
 ("recovery-machine.js"," async function historicalActiveManifest(data){\n",
  "  if(data.state==='active'&&data.candidateSHA===previousInstalledSHA&&await sha(previousInstalledText)===previousInstalledSHA)return {sha:previousInstalledSHA,receiverPins:JSON.parse(previousInstalledText).receiverFiles};\n"),
 ("review-retirement.js","  async function retainedManifest(data,current){\n",
  "    if(data?.state==='active'&&data.candidateSHA===previousInstalledSHA&&await hashBytes(new TextEncoder().encode(previousInstalledText))===previousInstalledSHA)return {sha:previousInstalledSHA,receiverPins:JSON.parse(previousInstalledText).receiverFiles};\n")):
    source=(root/"baseline"/name).read_text(encoding="utf-8")
    assert source.count(needle)==1
    new=source.replace(needle,declaration+needle+line)
    target=dest/name
    if target.exists():assert target.read_bytes()==new.encode("utf-8")
    else:target.write_bytes(new.encode("utf-8"))
    print(name,hashlib.sha256(new.encode("utf-8")).hexdigest())
