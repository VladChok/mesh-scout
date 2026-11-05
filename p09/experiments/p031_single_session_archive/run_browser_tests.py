"""Owner-private disposable Chrome, true IDB only; no extension, native messaging or DCC access."""
from pathlib import Path
import argparse,hashlib,json,threading,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--backup',type=Path,required=True);parser.add_argument('--controller',type=Path,required=True);parser.add_argument('--chrome',required=True);args=parser.parse_args()
BACKUP=args.backup
SOURCE=args.controller
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  body=b'<title>Isolated IDB archival prototype</title><p>No extension or DCC operations.</p>';self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*args):pass
raw=BACKUP.read_bytes();assert hashlib.sha256(raw).hexdigest()=='4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'
private=ROOT/'private-runtime';assert private.is_dir(),'Run owner-private setup once'
profile=private/('profile-'+uuid.uuid4().hex);assert not profile.exists()
with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
 assert server.server_port not in (17553,17556);threading.Thread(target=server.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{server.server_port}'
 with sync_playwright() as pw:
  ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=args.chrome,headless=True,args=['--disable-extensions','--disable-sync','--no-first-run','--disable-background-networking'])
  try:
   ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
   page=ctx.new_page();page.goto(origin+'/');page.evaluate('globalThis.fetch=()=>{throw Error("PROTOTYPE_NO_NETWORK")};globalThis.XMLHttpRequest=undefined;globalThis.WebSocket=undefined')
   for name in ['state_codec.js','archive_prototype.js','browser_tests.js']:page.add_script_tag(content=(ROOT/name).read_text('utf-8-sig'))
   result=page.evaluate('async p=>runArchiveTests(p.raw,p.controller)',{'raw':raw.decode('utf8'),'controller':SOURCE.read_text('utf8')})
   result['browser_version']=ctx.browser.version;result['headless']=True;result['extension_loaded']=False;result['primary_profile_accessed']=False
   result['source_files_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.iterdir() if p.is_file() and p.suffix in ['.js','.py','.ps1']}
   (ROOT/'TEST_RESULTS.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps({'status':result['status'],'tests':len(result['tests']),'dbSHA':result['original_dbSHA'],'rowSHA':result['original_rowSHA'],'scope':result['scope']}))
  finally:ctx.close()
 server.shutdown()
