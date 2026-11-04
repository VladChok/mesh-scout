from pathlib import Path
r=Path('/mnt/data/meshscout-p08-work/payload')

def change(file,orig,new,label):
 p=r/file
 s=p.read_text('utf-8')
 n=s.count(orig)
 assert n==1,(file,label,n)
 p.write_text(s.replace(orig,new),'utf-8')

# New native messaging bootstrap is a first-party extension action. Website scripts cannot call it.
change(Path('extension/direct-bridge.js'),
 "  let running=null;\n  const pending=new Map();",
 """  let running=null;
  const pending=new Map();
  const NATIVE_HOST='com.meshscout.bridge';
  async function bootstrap(force=false){
    const saved=await chrome.storage.local.get('bridgeToken');
    if(saved.bridgeToken && !force)return {paired:true,source:'saved'};
    if(!chrome.runtime.sendNativeMessage)throw Error('Native Messaging недоступен в Chrome.');
    let answer;
    try{answer=await chrome.runtime.sendNativeMessage(NATIVE_HOST,{cmd:'bootstrap'});}
    catch(e){throw Error('Установщик Mesh Scout не найден. Запусти MeshScout-Setup-P08.exe: '+String(e.message||e).slice(0,150));}
    if(!answer?.ok || typeof answer.token!=='string' || !/^[a-zA-Z0-9_-]{32,128}$/.test(answer.token))
      throw Error('Native Bridge: нет действующего ключа. Запусти Repair в Mesh Scout Setup.');
    await chrome.storage.local.set({bridgeToken:answer.token});
    return {paired:true,source:'native'};
  }
""",'bootstrap helper')
change(Path('extension/direct-bridge.js'),
 """    const {bridgeToken}=await chrome.storage.local.get('bridgeToken');
    if(!bridgeToken)throw Error('Blender не подключён. Запусти Blender → N → Mesh Scout → Pair Extension → Start Bridge.');
    try {
      const r=await fetch(BASE+path,{method:'POST',...options,headers:{Authorization:'Bearer '+bridgeToken,...options.headers},
        signal:AbortSignal.any([AbortSignal.timeout(12000),...(running?[running.controller.signal]:[])])});
      const data=await r.json();if(!r.ok)throw Error(data.error||'Bridge HTTP '+r.status);return data;
    }catch(e){if(e instanceof TypeError)throw Error('Blender недоступен. Запусти Blender → N → Mesh Scout → Start Bridge.');throw e;}
""",
 """    let {bridgeToken}=await chrome.storage.local.get('bridgeToken');
    if(!bridgeToken){await bootstrap();bridgeToken=(await chrome.storage.local.get('bridgeToken')).bridgeToken;}
    try {
      let r=await fetch(BASE+path,{method:'POST',...options,headers:{Authorization:'Bearer '+bridgeToken,...options.headers},
        signal:AbortSignal.any([AbortSignal.timeout(12000),...(running?[running.controller.signal]:[])])});
      // An installer repair may have rotated the key. Retry health only to avoid repeating an upload.
      if(r.status===403 && path==='/health'){
        try{await bootstrap(true);bridgeToken=(await chrome.storage.local.get('bridgeToken')).bridgeToken;
          r=await fetch(BASE+path,{method:'POST',...options,headers:{Authorization:'Bearer '+bridgeToken,...options.headers},
            signal:AbortSignal.timeout(12000)});}catch(_){}
      }
      const data=await r.json();if(!r.ok)throw Error(data.error||'Bridge HTTP '+r.status);return data;
    }catch(e){if(e instanceof TypeError)throw Error('Blender не запущен или Bridge не активен. Перезапусти Blender после установки.');throw e;}
""",'request bootstrap')
change(Path('extension/direct-bridge.js'),
 "  return {start,cancel,chunk,request,busy:()=>!!running};",
 "  return {start,cancel,chunk,request,bootstrap,busy:()=>!!running};",'expose bootstrap')
change(Path('extractor/direct-bridge.js'),
 "  let running=null;\n  const pending=new Map();",
 """  let running=null;
  const pending=new Map();
  const NATIVE_HOST='com.meshscout.bridge';
  async function bootstrap(force=false){
    const saved=await chrome.storage.local.get('bridgeToken');
    if(saved.bridgeToken && !force)return {paired:true,source:'saved'};
    if(!chrome.runtime.sendNativeMessage)throw Error('Native Messaging недоступен в Chrome.');
    let answer;
    try{answer=await chrome.runtime.sendNativeMessage(NATIVE_HOST,{cmd:'bootstrap'});}
    catch(e){throw Error('Установщик Mesh Scout не найден. Запусти MeshScout-Setup-P08.exe: '+String(e.message||e).slice(0,150));}
    if(!answer?.ok || typeof answer.token!=='string' || !/^[a-zA-Z0-9_-]{32,128}$/.test(answer.token))
      throw Error('Native Bridge: нет действующего ключа. Запусти Repair в Mesh Scout Setup.');
    await chrome.storage.local.set({bridgeToken:answer.token});
    return {paired:true,source:'native'};
  }
""",'extractor bootstrap')
# Use canonical source for everything (extractor isn't modified by P08 installer, preserve equality if repo build).
(r/'extractor/direct-bridge.js').write_text((r/'extension/direct-bridge.js').read_text('utf-8'),'utf-8')
change(Path('extension/background.js'),
 "    case 'DIRECT_SEND': {",
 "    case 'BRIDGE_AUTO_SETUP': return await DirectBridge.bootstrap();\n    case 'DIRECT_SEND': {",'background command')
change(Path('extension/direct-popup.js'),
 """    tabId=tab.id;
    await chrome.runtime.sendMessage({type:'SCAN_DOM',tabId});await refresh();setInterval(refresh,700);""",
 """    tabId=tab.id;
    try{
      const r=await chrome.runtime.sendMessage({type:'BRIDGE_AUTO_SETUP',tabId});
      if(r?.ok && r.result?.paired){
        $('direct-status').textContent='🟢 Сопряжение выполнено автоматически. Запусти Blender, Bridge включится при открытии.';
        const help=$('pair-token').closest('details');if(help)help.open=false;
      }
    }catch(_){/* Old/manual pairing continues working. */}
    await chrome.runtime.sendMessage({type:'SCAN_DOM',tabId});await refresh();setInterval(refresh,700);""",'popup auto setup')

addon=r/'addon/__init__.py'
s=addon.read_text('utf-8')
s=s.replace("'version': (0, 6, 0),","'version': (0, 8, 0),",1)
needle="def _direct_tick():\n"
assert s.count(needle)==1
insert='''def _autostart_config():
    path = Path(bpy.utils.user_resource('CONFIG')) / 'mesh-scout-autostart.json'
    try:
        return json.loads(path.read_text(encoding='utf-8')).get('enabled') is True
    except (OSError, ValueError, TypeError):
        return False


def _set_autostart(enabled):
    path = Path(bpy.utils.user_resource('CONFIG')) / 'mesh-scout-autostart.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'enabled': bool(enabled)}), encoding='utf-8')


def _autostart_receiver():
    global RECEIVER
    if RECEIVER is not None or not _autostart_config():
        return None
    try:
        pair = json.loads(_credentials().read_text(encoding='utf-8'))
        options = bpy.context.scene.mesh_scout_bridge
        RECEIVER = Receiver(pair['origin'], pair['token'],
            import_root=os.environ.get('MESH_SCOUT_IMPORT_ROOT') or bpy.path.abspath(options.originals_dir))
        SESSION.status = 'Mesh Scout: Bridge 127.0.0.1:17553 запущен автоматически.'
    except OSError as exc:
        SESSION.status = 'Bridge автозапуск HOLD: порт 17553 занят или недоступен: ' + str(exc)[:100]
    except Exception as exc:
        SESSION.status = 'Bridge автозапуск HOLD: ' + str(exc)[:140]
    return None  # One-shot; existing Blender main timer handles import jobs.


class MESHSCOUT_OT_autostart(bpy.types.Operator):
    bl_idname = 'mesh_scout.toggle_autostart'
    bl_label = 'Автозапуск Bridge: переключить'

    def execute(self, context):
        enabled = not _autostart_config()
        _set_autostart(enabled)
        SESSION.status = 'Автозапуск Bridge: ' + ('ВКЛ' if enabled else 'ВЫКЛ') + ' (со следующего запуска Blender)'
        return {'FINISHED'}


'''
s=s.replace(needle,insert+needle,1)
needle="        box.operator('mesh_scout.pair_extension')\n"
assert s.count(needle)==1
s=s.replace(needle,"        box.label(text='Автозапуск: ' + ('ВКЛ' if _autostart_config() else 'ВЫКЛ'))\n        box.operator('mesh_scout.toggle_autostart')\n"+needle,1)
s=s.replace("CLASSES = (MESHSCOUT_OT_bridge,", "CLASSES = (MESHSCOUT_OT_autostart, MESHSCOUT_OT_bridge,",1)
needle="    if not bpy.app.timers.is_registered(_timer):\n        bpy.app.timers.register(_timer, first_interval=2.0, persistent=True)"
assert s.count(needle)==1
s=s.replace(needle,needle+"\n    if _autostart_config() and not bpy.app.timers.is_registered(_autostart_receiver):\n        bpy.app.timers.register(_autostart_receiver, first_interval=1.0)",1)
needle="    if bpy.app.timers.is_registered(_timer):\n        bpy.app.timers.unregister(_timer)"
assert s.count(needle)==1
s=s.replace(needle,needle+"\n    if bpy.app.timers.is_registered(_autostart_receiver):\n        bpy.app.timers.unregister(_autostart_receiver)",1)
addon.write_text(s,'utf-8')
manifest=r/'addon/blender_manifest.toml';s=manifest.read_text('utf-8');assert s.count('version = "0.6.0"')==1;manifest.write_text(s.replace('version = "0.6.0"','version = "0.8.0"'),'utf-8')
print('Patched JS+Python')
