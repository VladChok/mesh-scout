"""Pinned file-only deployment transaction. No application, ACL or pairing action.

Local operator supplies an independently reviewed manifest SHA. All destinations
and bytes are named before prepare/apply. Existing backups are never overwritten.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from uuid import uuid4


def need(value, code):
    if not value:
        raise ValueError(code)


def safe(path, *, missing=False):
    p=Path(path)
    need(p.is_absolute() and '..' not in p.parts and not str(p).startswith(('\\\\','//')), 'HOLD_DEPLOY_PATH')
    for part in [*reversed(p.parents),p]:
        try:s=part.lstat()
        except FileNotFoundError:
            need(missing,'HOLD_DEPLOY_MISSING');continue
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400,'HOLD_DEPLOY_REPARSE')
    return p


def sha(path):
    p=safe(path);need(p.is_file(),'HOLD_DEPLOY_FILE')
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_new(path,data):
    safe(path,missing=True)
    with path.open('xb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())


def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()


def security_descriptor(path):
    """Read only owner/group/DACL. Never change permissions to make install pass.

    https://learn.microsoft.com/windows/win32/api/securitybaseapi/nf-securitybaseapi-getfilesecurityw
    """
    path=safe(path)
    if os.name!='nt':
        info=path.stat();return (info.st_uid,info.st_gid,stat.S_IMODE(info.st_mode))
    import ctypes
    from ctypes import wintypes
    api=ctypes.WinDLL('advapi32',use_last_error=True).GetFileSecurityW
    api.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    api.restype=wintypes.BOOL
    size=wintypes.DWORD()
    api(str(path),7,None,0,ctypes.byref(size))
    need(ctypes.get_last_error()==122 and 0<size.value<=65536,'HOLD_DEPLOY_SECURITY_READ')
    data=ctypes.create_string_buffer(size.value)
    need(api(str(path),7,data,len(data),ctypes.byref(size)) and size.value<=len(data),'HOLD_DEPLOY_SECURITY_READ')
    return data.raw[:size.value]


class Transaction:
    def __init__(self, manifest, expected):
        self.path=safe(manifest)
        need(isinstance(expected,str) and re.fullmatch('[0-9a-f]{64}',expected) and sha(self.path)==expected,'HOLD_DEPLOY_MANIFEST_SHA')
        self.pin=expected;self.cfg=json.loads(self.path.read_bytes())
        c=self.cfg
        need(set(c)=={'schema','stage_root','backup_root','roots','files'} and c['schema']=='mesh-scout-p04-file-deploy/v1','HOLD_DEPLOY_SCHEMA')
        self.stage=safe(c['stage_root'],missing=True);self.backup=safe(c['backup_root'],missing=True)
        need(not self.backup.is_relative_to(self.stage) and not self.stage.is_relative_to(self.backup),'HOLD_DEPLOY_ROOT')
        need(set(c['roots']) <= {'extension','maya_scripts','maya_shelves','runtime','diagnostics'} and c['roots'],'HOLD_DEPLOY_ROOT')
        self.roots={k:safe(v,missing=True) for k,v in c['roots'].items()}
        roots=list(self.roots.values())
        need(all(not a.is_relative_to(b) and not b.is_relative_to(a) for i,a in enumerate(roots) for b in roots[i+1:]),'HOLD_DEPLOY_OVERLAP')
        need(all(not r.is_relative_to(self.stage) and not self.stage.is_relative_to(r) and not self.backup.is_relative_to(r) and not r.is_relative_to(self.backup) for r in roots),'HOLD_DEPLOY_OVERLAP')
        need(isinstance(c['files'],list) and 0<len(c['files'])<=1000,'HOLD_DEPLOY_LIMIT')
        seen=set();self.rows=[]
        for row in c['files']:
            need(set(row)=={'root','relative','source','old_sha256','new_sha256'},'HOLD_DEPLOY_SCHEMA')
            need(row['root'] in self.roots,'HOLD_DEPLOY_ROOT')
            for key in ('relative','source'):
                s=row[key];need(isinstance(s,str) and s,'HOLD_DEPLOY_PATH');p=PurePosixPath(s)
                need(not p.is_absolute() and '..' not in p.parts and '\\' not in s and ':' not in s and p.as_posix()==s and all(not x.endswith((' ','.')) for x in p.parts),'HOLD_DEPLOY_PATH')
            need(re.fullmatch('[0-9a-f]{64}',row['new_sha256']) and (row['old_sha256'] is None or re.fullmatch('[0-9a-f]{64}',row['old_sha256'])),'HOLD_DEPLOY_FILE_SHA')
            target=self.roots[row['root']]/row['relative'];source=self.stage/row['source']
            need(str(target).casefold() not in seen,'HOLD_DEPLOY_ALIAS');seen.add(str(target).casefold())
            self.rows.append((row,target,source))
        self.journal=self.backup/'journal.json'

    def baseline(self):
        need(sha(self.path)==self.pin,'HOLD_DEPLOY_MANIFEST_SHA')
        for r,t,s in self.rows:
            safe(t,missing=True)
            need(sha(s)==r['new_sha256'],'HOLD_DEPLOY_SOURCE_SHA')
            need((not t.exists()) if r['old_sha256'] is None else (t.is_file() and sha(t)==r['old_sha256']),'HOLD_DEPLOY_BASELINE')

    def prepare(self):
        self.baseline();need(not self.backup.exists(),'HOLD_DEPLOY_BACKUP_EXISTS')
        self.backup.mkdir(parents=True)
        saved=[]
        for i,(r,t,s) in enumerate(self.rows):
            if r['old_sha256'] is not None:
                path=self.backup/(str(i)+'.original');write_new(path,t.read_bytes())
                need(sha(path)==r['old_sha256'],'HOLD_DEPLOY_BACKUP_SHA')
                # Restore rehearsal changes only a new file under the backup.
                rehearsal=self.backup/(str(i)+'.restore-rehearsal');write_new(rehearsal,path.read_bytes())
                need(sha(rehearsal)==r['old_sha256'],'HOLD_DEPLOY_REHEARSAL')
            saved.append(dict(index=i,old_sha256=r['old_sha256'],new_sha256=r['new_sha256']))
        write_new(self.backup/'prepared.json',canonical(dict(manifest_sha256=self.pin,files=saved,status='PREPARED')))
        return dict(status='PREPARED',files=len(saved))

    def _replace(self,t,data):
        safe(t,missing=True);t.parent.mkdir(parents=True,exist_ok=True);safe(t.parent)
        temp=t.with_name('.p04-'+uuid4().hex+'.tmp')
        try:
            write_new(temp,data)
            # MoveFileEx/os.replace transfers the temp file's descriptor. Refuse
            # BEFORE replacement if natural inheritance would alter an existing
            # owner/group/DACL. There is no ACL setter or permission fallback.
            if t.exists():need(security_descriptor(t)==security_descriptor(temp),'HOLD_DEPLOY_SECURITY_DESCRIPTOR')
            os.replace(temp,t)
        finally:
            if temp.exists():temp.unlink()  # Only this exact transaction-created file.

    def _save_journal(self,status,done):
        self._replace(self.journal,canonical(dict(manifest_sha256=self.pin,status=status,applied=done)))

    def apply(self):
        self.baseline()
        p=json.loads((self.backup/'prepared.json').read_bytes())
        expected=[dict(index=i,old_sha256=r['old_sha256'],new_sha256=r['new_sha256']) for i,(r,t,s) in enumerate(self.rows)]
        need(p==dict(manifest_sha256=self.pin,status='PREPARED',files=expected) and not self.journal.exists(),'HOLD_DEPLOY_NOT_PREPARED')
        for i,(r,t,s) in enumerate(self.rows):
            if r['old_sha256'] is not None:need(sha(self.backup/(str(i)+'.original'))==r['old_sha256'],'HOLD_DEPLOY_BACKUP_SHA')
        done=[];self._save_journal('APPLYING',done)
        try:
            for i,(r,t,s) in enumerate(self.rows):
                # Detect a concurrent edit immediately before the replacement.
                need((not t.exists()) if r['old_sha256'] is None else sha(t)==r['old_sha256'],'HOLD_DEPLOY_BASELINE')
                data=s.read_bytes();need(hashlib.sha256(data).hexdigest()==r['new_sha256'],'HOLD_DEPLOY_SOURCE_SHA')
                # Record intent before replacing. Recovery accepts either old or
                # new bytes for this row if the process stops at the boundary.
                done.append(i);self._save_journal('APPLYING',done)
                self._replace(t,data)
                need(sha(t)==r['new_sha256'],'HOLD_DEPLOY_WRITE_SHA')
            self._save_journal('INSTALLED',done)
            return dict(status='INSTALLED_FILES_ONLY',files=len(done),apps_reloaded=False)
        except BaseException:
            self.rollback()
            raise

    def rollback(self):
        j=json.loads(self.journal.read_bytes());need(j['manifest_sha256']==self.pin,'HOLD_DEPLOY_JOURNAL')
        need(j['status'] in ('APPLYING','INSTALLED'),'HOLD_DEPLOY_JOURNAL')
        applied=j['applied']
        need(isinstance(applied,list) and all(type(i) is int for i in applied) and applied==list(range(len(applied))) and len(applied)<=len(self.rows),'HOLD_DEPLOY_JOURNAL')
        # Refuse to clobber later user edits; preserve the evidence on failure.
        changed=[];restore={}
        for i in applied:
            r,t,s=self.rows[i];safe(t,missing=True)
            current=sha(t) if t.is_file() else None
            need(current in (r['old_sha256'],r['new_sha256']),'HOLD_DEPLOY_CHANGED_AFTER_INSTALL')
            if current==r['new_sha256']:changed.append(i)
            if r['old_sha256'] is not None:
                backup=safe(self.backup/(str(i)+'.original'));data=backup.read_bytes()
                need(hashlib.sha256(data).hexdigest()==r['old_sha256'],'HOLD_DEPLOY_BACKUP_SHA');restore[i]=data
        for i in reversed(changed):
            r,t,s=self.rows[i]
            safe(t);need(t.is_file() and sha(t)==r['new_sha256'],'HOLD_DEPLOY_CHANGED_AFTER_INSTALL')
            if r['old_sha256'] is None:t.unlink()  # Exact new file, matched to our bytes above.
            else:
                self._replace(t,restore[i]);need(sha(t)==r['old_sha256'],'HOLD_DEPLOY_RESTORE_SHA')
        self._save_journal('ROLLED_BACK',j['applied'])
        return dict(status='ROLLED_BACK_FILES_ONLY',apps_reloaded=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','apply','rollback'])
    p.add_argument('--manifest',required=True,type=Path);p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();print(json.dumps(getattr(Transaction(a.manifest,a.manifest_sha256),a.action)()))
