"""Private isolated fixture scaffolding, reused frozen P03.1 and G0A codec."""
import hashlib,json,os,shutil,subprocess,uuid
from pathlib import Path
ID='phnlbpccdjaoiekeaideeabkmfjpmlmi'
TOKEN='qa-only-recovery-key-000000000000000000000000000000'
TARGET='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'
BASE='e02ac6385cab7dd9dd2f4971c856590c9b6db06b'
def exact_package(repo,head,dest,prefix='p09/payload/extension'):
    names=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only',head,'--',prefix],text=True).splitlines()
    assert names and not dest.exists()
    for n in names:
        f=dest/Path(n).relative_to(prefix);f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(subprocess.check_output(['git','-C',str(repo),'show',head+':'+n]))
    return {p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in dest.rglob('*') if p.is_file()}
def private_guard(path):
    code=r'''$a=Get-Acl -LiteralPath $env:P032_PRIVATE;$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$ids=@($a.Access|ForEach-Object{$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value});if(-not $a.AreAccessRulesProtected -or $ids.Count -ne 2 -or $sid -notin $ids -or 'S-1-5-18' -notin $ids){throw 'PRIVATE_QA_ROOT_HOLD'};'OWNER_SYSTEM_ONLY' '''
    assert subprocess.check_output([shutil.which('pwsh') or 'powershell','-NoProfile','-Command',code],env={**os.environ,'P032_PRIVATE':str(path)},text=True).strip()=='OWNER_SYSTEM_ONLY'
def isolated_manifest(ext,network=False):
    m=json.loads((ext/'manifest.json').read_text())
    m['permissions'].remove('nativeMessaging')
    m['host_permissions']=['http://127.0.0.1/*'] if network else []
    (ext/'manifest.json').write_text(json.dumps(m),encoding='utf8',newline='\n')
def launch(pw,chrome,profile,ext):
    ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=chrome,headless=True,ignore_default_args=['--disable-extensions'],accept_downloads=True,args=['--enable-unsafe-extension-debugging','--disable-sync','--no-first-run','--disable-background-networking'])
    assert ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id']==ID
    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
    return ctx,worker
def build_frozen_prepared(pw,repo,chrome,private,backup):
    raw=backup.read_bytes();assert len(raw)==3339 and hashlib.sha256(raw).hexdigest()=='4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'
    ext=private/'frozen-extension';exact_package(repo,BASE,ext);isolated_manifest(ext)
    ctx,sw=launch(pw,chrome,private/'frozen-profile',ext)
    try:
        sw.evaluate('''async ([raw,key])=>{const b=JSON.parse(raw),s=createP031StateCodec().decode(b.dbGraph);await P03ReviewStore.atomic(async a=>{if(a.snapshot.stores.some(x=>x.values.length))throw Error('QA_EMPTY_ONLY');await a.write((sessions,chunks)=>{for(const st of s.stores)for(const r of st.values)(st.name==='sessions'?sessions:chunks).add(r);});});await chrome.storage.local.set({bridgeToken:key});await chrome.storage.session.remove('directStatus');}''',[raw.decode(),TOKEN])
        page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html')
        page.locator('#backup').set_input_files(str(backup));page.locator('#prepare').click()
        page.wait_for_function("()=>!document.querySelector('#challenge').disabled")
        # Explicit isolated construction only: make the previous challenge expired.
        sw.evaluate('''async()=>P03ReviewStore.atomic(async a=>{const c=a.snapshot.stores.find(x=>x.name==='sessions').values.find(x=>x.id.endsWith('~control')),record={...c,data:{...c.data,created:Date.now()-3600000}};delete record.mac;const key=await crypto.subtle.importKey('raw',new TextEncoder().encode((await chrome.storage.local.get('bridgeToken')).bridgeToken),{name:'HMAC',hash:'SHA-256'},false,['sign']);const mac=Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',key,new TextEncoder().encode('mesh-scout-recovery-record/v1\\n'+p031RecoveryCanonical(record)))),x=>x.toString(16).padStart(2,'0')).join('');await a.write(s=>s.put({...record,mac}));})''')
        graph=sw.evaluate('async()=>createP031StateCodec().encode(await P03ReviewStore.snapshot())')
        assert sw.evaluate('async()=>Object.hasOwn(await chrome.storage.session.get("directStatus"),"directStatus")') is False
        assert sw.evaluate('async()=>{const s=await P03ReviewStore.snapshot();return s.stores.find(x=>x.name==="sessions").values.length}')==3
        (private/'prepared-fixture.private.json').write_text(json.dumps(graph),encoding='utf8',newline='\n')
        return graph
    finally:ctx.close()
def transfer_prepared(sw,graph):
    sw.evaluate('''async ([graph,key])=>{const s=createP031StateCodec().decode(graph);await P03ReviewStore.atomic(async a=>{if(a.snapshot.stores.some(x=>x.values.length))throw Error('QA_FRESH_CANDIDATE_ONLY');await a.write((rows,parts)=>{for(const st of s.stores)for(const v of st.values)(st.name==='sessions'?rows:parts).add(v);});});await chrome.storage.local.set({bridgeToken:key});await chrome.storage.session.remove('directStatus');}''',[graph,TOKEN])
