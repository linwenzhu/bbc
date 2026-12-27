from arch import *
import subprocess,sys,ast
from collections import Counter
def signatures(code):
    result=[]
    for path,f in objects(code):
        if not f.co_flags&1 or f.co_name.startswith('<'): continue
        count=f.co_argcount+f.co_kwonlyargcount+bool(f.co_flags&4)+bool(f.co_flags&8)
        result.append((f.co_name,tuple(f.co_varnames[:count]),f.co_argcount,f.co_kwonlyargcount,bool(f.co_flags&4),bool(f.co_flags&8)))
    return Counter(result)
def tree_sigs(tree):
    result=[]
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            a=node.args
            args=a.args+a.kwonlyargs+[v for v in (a.vararg,a.kwarg) if v]
            result.append((node.name,tuple(v.arg for v in args),len(a.args),len(a.kwonlyargs),bool(a.vararg),bool(a.kwarg)))
    return Counter(result)
def run(name):
    p=Path('work/sample.pyc') if name=='sample' else (root if name=='BBchannelUI' else pyz)/(name+'.pyc')
    out=Path('work/results')/(name+'.py')
    try:
        proc=subprocess.run([str(Path(sys.executable).parent/'uncompyle6'),str(p)],capture_output=True,timeout=240)
    except subprocess.TimeoutExpired as e:
        out.with_suffix('.partial').write_bytes(e.stdout or b'')
        print('FAIL timeout',name,240,len(e.stdout or b''),flush=True)
        return
    out.write_bytes(proc.stdout)
    out.with_suffix('.log').write_bytes(proc.stderr)
    c=xdis.load_module(str(p))[3]
    source=proc.stdout.decode()
    expected=signatures(c)
    info=[name,len(list(objects(c)))-1, sum(expected.values()),proc.returncode,len(source.splitlines())]
    status='PASS'
    if proc.returncode or '# okay decompiling ' not in source or 'Parse error' in source or 'failed' in proc.stderr.decode().lower():status='FAIL tool'
    try:
        tree=ast.parse(source,feature_version=(3,6))
        actual=tree_sigs(tree)
        info.extend([sum(actual.values()),sum((expected-actual).values()),sum((actual-expected).values())])
        if actual!=expected and status=='PASS':status='FAIL signatures'
        if actual!=expected:print('diff',name,list((expected-actual).keys())[:3],list((actual-expected).keys())[:3])
    except SyntaxError as e:
        info.extend(['syntax',e.lineno,e.msg])
        if status=='PASS':status='FAIL syntax'
    print(status,*info,proc.stderr.decode()[-160:].strip(),flush=True)
for name in sys.argv[1:]:run(name)
