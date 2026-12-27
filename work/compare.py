import ast, os, marshal, collections, sys
folder=sys.argv[1] if len(sys.argv)>1 else 'work/results'
root='work/extract/BBchannel.exe_extracted/'
def walk(c,p=''):
    yield p,c
    for sub in c.co_consts:
        if isinstance(sub,type(c)):
            yield from walk(sub,p+'.'+sub.co_name)
def signatures(c):
    return collections.Counter((k, f.co_argcount,f.co_kwonlyargcount,f.co_flags&12,
        f.co_varnames[:f.co_argcount+f.co_kwonlyargcount+bool(f.co_flags&4)+bool(f.co_flags&8)])
        for k,f in walk(c) if f.co_flags&1 and not f.co_name.startswith('<'))
def compare(name):
    src=open(folder+'/'+name+'.py',encoding='utf8',errors='replace').read()
    if folder=='work/results' and '# okay decompiling ' not in src:
        print(name,'FAIL incomplete')
        return
    path='work/sample.pyc' if name=='sample' else root+('' if name=='BBchannelUI' else 'PYZ-00.pyz_extracted/')+name+'.pyc'
    with open(path,'rb') as f:
        f.read(12)
        original=marshal.load(f)
    try:
        tree=ast.parse(src)
        restored=compile(tree,'<static>','exec',dont_inherit=True)
    except SyntaxError as e:
        print(name,'FAIL syntax',e.lineno,e.msg)
        return
    a,b=signatures(original),signatures(restored)
    print(name,'PASS' if a==b else 'FAIL','signatures',sum(a.values()),sum(b.values()),'missing',sum((a-b).values()),'extra',sum((b-a).values()))
    if a!=b: print(list((a-b).keys())[:2],list((b-a).keys())[:2])
    old=list(walk(original))
    new=list(walk(restored))
    aa=collections.Counter((k,f.co_code,f.co_names,f.co_varnames,f.co_freevars,f.co_cellvars) for k,f in old)
    bb=collections.Counter((k,f.co_code,f.co_names,f.co_varnames,f.co_freevars,f.co_cellvars) for k,f in new)
    print('co_code+names',sum((aa&bb).values()),len(old),len(new))
for name in sorted(os.listdir(folder)):
    if name.endswith('.py'): compare(name[:-3])
