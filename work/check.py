from pathlib import Path
import hashlib, marshal, struct, zlib, xdis, contextlib, io
root = Path('work/extract/BBchannel.exe_extracted')
pyz = root/'PYZ-00.pyz_extracted'
exe = Path('work/input/BBchannel/dist/BBchannel64/BBchannel.exe')
core = 'BBchannelUI FGObattle advancedSetting unlimitedPool device servantSelector imageRecognition mumudevice gameCrushRestart mumuApi'.split()
def verify():
    b = exe.read_bytes()
    assert len(b)==6349523 and hashlib.sha256(b).hexdigest()=='9ae07a667eb3705a5775bef56c50f9d476aeb5ea5d856022d787d5ff7b20f102'
    sig,sz,off,n,ver,dll=struct.unpack_from('>8sIIII64s',b,len(b)-88)
    assert sig==b'MEI\014\013\012\013\016' and ver==36 and dll.rstrip(b'\0')==b'python36.dll'
    base=len(b)-sz
    i=base+off
    assert i+n==len(b)-88
    paths=set()
    count=0
    def check(p,data):
        magic=b'\x33\x0d\x0d\x0a'
        expected=data if data.startswith(magic) else magic+bytes(8)+data
        assert p not in paths and p.read_bytes()==expected,p
        paths.add(p)
    while i<base+off+n:
        l,o,c,u,f,t=struct.unpack_from('>IIIIBc',b,i)
        name=b[i+18:i+l].rstrip(b'\0').decode()
        assert l>=18 and o+c<=off
        data=b[base+o:base+o+c]
        if f: data=zlib.decompress(data)
        assert len(data)==u
        if t==b'z':
            z=data
            assert (root/name).read_bytes()==z
        else:
            check(root/(name+'.pyc'),data)
        count+=1
        i+=l
    assert count==14 and i==base+off+n
    assert z[:8]==b'PYZ\0\x33\x0d\x0d\x0a'
    end=struct.unpack_from('>I',z,8)[0]
    toc=marshal.loads(z[end:])
    assert len(toc)==len(dict(toc))==991
    for name,(t,o,s) in toc:
        assert 12<=o<o+s<=end and t in (0,1)
        p=pyz.joinpath(*name.split('.'))
        p=p/'__init__.pyc' if t else p.with_suffix('.pyc')
        check(p,zlib.decompress(z[o:o+s]))
    assert set(root.rglob('*.pyc'))==paths
    print('PASS CArchive 14, PYZ 991, PYC',len(paths))
    errors=[]
    for p in sorted(paths):
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                v,_,magic,c,*_=xdis.load_module(str(p))
            assert v[:2]==(3,6) and magic==3379 and xdis.iscode(c)
        except Exception as e: errors.append((p.relative_to(root),str(e).splitlines()[-1]))
    print('xdis',xdis.__version__,len(paths)-len(errors),'PASS',len(errors),'FAIL')
    for e in errors: print(*e)
if __name__=='__main__':verify()
