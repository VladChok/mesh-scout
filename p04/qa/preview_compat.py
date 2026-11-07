"""Source-only IMAGE16/P04 overlay closure. Never reads a browser profile or history.

Only known accepted core bytes + exact approved P04 additions can be re-sealed.
The actual machine/retirement verifiers and historical authenticated rows are
untouched. Legacy9 is deliberately outside this operator-history compatibility.
"""
import copy
import hashlib
import json
from pathlib import Path

IMAGE16_COHORT_SHA='6da74d7940d496b82ed70494c120c435332a75a223f339323978778a83510d3c'
LEGACY_COHORT_SHA='330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad'
REQUIRED=('background.js','recovery-core.js','recovery-codec.js','recovery-diagnostics.js',
          'recovery-machine.js','recovery-ui.js','recovery.html','review-store.js','review-controller.js',
          'review-retirement.js','direct-bridge.js','review-ui.js','direct-popup.js')
ADDONS={
    'forge-controller.js':'83032a1f00ac728877990be2578aa50a556b2e5ffb90d8c090aa98df462bf685',
    'forge-background.js':'762e06fda9b20a297f126ece923e3c03b35234a95fc0399b1415eb3191580708',
    'forge-ui.js':'854a1e25bf00e2db399d826c03f81ba51a06627f3a1fb9eabb9f59bb87d7c358',
}
SUFFIX="\nimportScripts('forge-controller.js','forge-background.js');\n"
ROUTE="\n  if(String(message?.type).startsWith('P04_FORGE_')){void P04Forge.handle(message,sender).then(sendResponse);return true;}"
TAG='<script src="forge-ui.js"></script>'
FOLD='\n/* P04 bundled source: authenticated by the closed thirteen-file current cohort. */\n'
RECOVERY_COPY='HOLD · Проверка сохранённой истории отправок или файлов расширения не пройдена. Открой диагностику. Не повторяй отправку и не удаляй историю.'
OFF_COPY='Захват выключен. Нажми «Найти на странице», дождись перезагрузки 3D-сцены и повтори Preview.'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def require(ok,code):
    if not ok:raise ValueError(code)


def inventory(root):
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def approved_manifest():
    path=Path(__file__).resolve().parents[2]/'p09/candidates/p033-image16/integration/extension/recovery-machine-cohort.json'
    raw=path.read_bytes()
    require(sha(raw)==IMAGE16_COHORT_SHA,'HOLD_PREVIEW_APPROVED_SOURCE')
    data=json.loads(raw)
    require(set(data)=={'format','extensionFiles','receiverFiles'} and tuple(data['extensionFiles'])==REQUIRED,'HOLD_PREVIEW_SCHEMA')
    return data


def rebuild(extension_root):
    """Transform only a newly staged known v4/P04 copy; never self-seal unknown code.

    Five files change. Three existing standalone additions remain byte-identical
    but inert: no entry point imports them after folding. Their authoritative
    code is inside the two already-attested13 files instead.
    """
    root=Path(extension_root).absolute()
    require(root.is_dir() and root.resolve()==root,'HOLD_PREVIEW_PATH')
    for path in [*root.parents,root,*root.rglob('*')]:
        require(not path.is_symlink() and not (getattr(path.lstat(),'st_file_attributes',0)&0x400),'HOLD_PREVIEW_PATH')
    before=inventory(root)
    raw=(root/'recovery-machine-cohort.json').read_bytes()
    require(sha(raw)==IMAGE16_COHORT_SHA,'HOLD_PREVIEW_UNKNOWN_COHORT')
    data=approved_manifest()
    require(json.loads(raw)==data,'HOLD_PREVIEW_UNKNOWN_COHORT')
    for name in REQUIRED:
        if name!='background.js':require(before.get(name)==data['extensionFiles'][name],'HOLD_PREVIEW_CURRENT_SOURCE')
    for name,expected in ADDONS.items():require(before.get(name)==expected,'HOLD_PREVIEW_P04_SOURCE')
    background=(root/'background.js').read_bytes().decode('utf8')
    require(background.endswith(SUFFIX) and background.count(SUFFIX)==1 and background.count(ROUTE)==1,'HOLD_PREVIEW_OVERLAY_SHAPE')
    original=background[:-len(SUFFIX)].replace(ROUTE,'',1)
    require(sha(original.encode())==data['extensionFiles']['background.js'],'HOLD_PREVIEW_CURRENT_SOURCE')
    html=(root/'review.html').read_bytes().decode('utf8')
    require(html.count(TAG)==1 and html.count('<script src="review-ui.js"></script>')==1,'HOLD_PREVIEW_OVERLAY_SHAPE')
    popup=(root/'direct-popup.js').read_bytes().decode('utf8')
    require(popup.count('    unknown:')==1 and popup.count("else $('direct-status').textContent=r.error;return;")==1,'HOLD_PREVIEW_POPUP_SHAPE')
    popup=popup.replace('    unknown:','    recovery_hold:'+json.dumps(RECOVERY_COPY,ensure_ascii=False)+',\n    unknown:',1)
    popup=popup.replace("else $('direct-status').textContent=r.error;return;",
        "else $('direct-status').textContent=r.error==='REVIEW_ENABLE_RIPPER'?"+json.dumps(OFF_COPY,ensure_ascii=False)+":r.error;return;",1)
    patches={
        'background.js':background[:-len(SUFFIX)].encode()+FOLD.encode()+(root/'forge-controller.js').read_bytes()+b'\n'+(root/'forge-background.js').read_bytes()+b'\n',
        'review-ui.js':(root/'review-ui.js').read_bytes()+FOLD.encode()+(root/'forge-ui.js').read_bytes()+b'\n',
        'direct-popup.js':popup.encode(),
        'review.html':html.replace(TAG,'',1).encode(),
    }
    new=copy.deepcopy(data)
    new['extensionFiles']={name:sha(patches.get(name,(root/name).read_bytes())) for name in REQUIRED}
    patches['recovery-machine-cohort.json']=(json.dumps(new,ensure_ascii=False,indent=2)+'\n').encode()
    require(inventory(root)==before,'HOLD_PREVIEW_SOURCE_CHANGED')
    for name,content in patches.items():(root/name).write_bytes(content)
    after=inventory(root)
    require({name for name in before if before[name]!=after[name]}==set(patches)
            and set(before)==set(after),'HOLD_PREVIEW_CHANGE_SCOPE')
    return dict(schema='mesh-scout-p04-preview-compat/v1',before_cohort_sha256=IMAGE16_COHORT_SHA,
                cohort_sha256=sha(patches['recovery-machine-cohort.json']),changed_files=sorted(patches),
                attested_p04_code={'background.js':['forge-controller.js','forge-background.js'],'review-ui.js':['forge-ui.js']},
                inert_addons=ADDONS.copy(),core_verifiers_changed=False,history_migration=False)
