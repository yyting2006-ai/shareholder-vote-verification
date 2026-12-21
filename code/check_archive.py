"""Verify all original distribution files before producing new outputs. Uses only Python."""
from pathlib import Path
import hashlib,sys
base=Path(__file__).resolve().parents[1]
def check():
    path=base/'SHA256SUMS'
    if not path.exists():raise SystemExit('Extract the whole replication archive first.')
    n=0;failed=[];seen=set()
    for line in path.read_text('utf8').splitlines():
        h,rel=line.split('  ',1)
        t=(base/rel).resolve()
        if base not in t.parents or rel in seen:raise ValueError('Unexpected path in archive manifest')
        seen.add(rel)
        if not t.exists():
            failed.append((rel,'missing'))
        else:
            with t.open('rb') as f:value=hashlib.file_digest(f,'sha256').hexdigest()
            if value!=h:failed.append((rel,'content changed'))
        n+=1
    if failed:
        for r in failed:print(*r)
        raise SystemExit('Files failed the archive check. Use an unchanged extraction for initial verification.')
    print('Verified',n,'files against the supplied SHA-256 manifest.')
if __name__=='__main__':check()
