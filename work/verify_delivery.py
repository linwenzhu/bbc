import os, marshal, dis, collections
root='work/extract/BBchannel.exe_extracted/'
out='outputs/BBchannel-Python/'
code=type(compile('','','exec'))
def load(path):
    with open(path,'rb') as f:
        assert f.read(4)==b'\x33\x0d\x0d\x0a'
        f.read(8)
        c=marshal.load(f)
        assert not f.read(1)
        return c
def walk(c,p=''):
    yield p,c
    for sub in c.co_consts:
        if isinstance(sub,code): yield from walk(sub,p+'.'+sub.co_name)
def const(v):
    if isinstance(v,code): return ('code',v.co_name)
    if isinstance(v,tuple):return ('tuple',tuple(map(const,v)))
    if isinstance(v,frozenset):return ('frozenset',frozenset(map(const,v)))
    return (type(v).__name__,repr(v))
def fingerprint(c):
    return (c.co_argcount,c.co_kwonlyargcount,c.co_flags,c.co_code,c.co_names,c.co_varnames,c.co_freevars,c.co_cellvars,tuple(map(const,c.co_consts)))
def jumps(c):
    return tuple((i.offset,i.opname,i.argval) for i in dis.get_instructions(c) if i.opcode in dis.hasjabs or i.opcode in dis.hasjrel)
def compare(a,b,fn):
    return sum((collections.Counter((k,fn(f)) for k,f in a)&collections.Counter((k,fn(f)) for k,f in b)).values())
names=set()
totals=[0]*5
for folder in ['verified','partial']:
    for filename in sorted(os.listdir(out+folder)):
        name=filename.split('.')[0]
        names.add(name)
        path=root+('' if name=='BBchannelUI' else 'PYZ-00.pyz_extracted/')+name+'.pyc'
        original=load(path)
        data=open(out+folder+'/'+filename,'rb').read()
        try:restored=compile(data,filename,'exec',dont_inherit=True)
        except SyntaxError as e:
            print(name,'FAIL',e.lineno,e.msg)
            continue
        a,b=list(walk(original)),list(walk(restored))
        results=[len(a),len(b),compare(a,b,fingerprint),compare(a,b,jumps),compare(a,b,lambda c:tuple(map(const,c.co_consts)))]
        totals=[x+y for x,y in zip(totals,results)]
        print(name,'PASS compile',*results)
        if name=='device':
            for k,x in a:
                y=dict(b)[k]
                if tuple(map(const,x.co_consts))!=tuple(map(const,y.co_consts)):
                    print('const diff',k,len(x.co_consts),len(y.co_consts))
        if name=='imageRecognition':
            for k in ['.Template.match','.Template.findBest','.exist','.wait']:
                x,y=dict(a)[k],dict(b)[k]
                print(k,'fingerprint',fingerprint(x)==fingerprint(y),'jumps',jumps(x)==jumps(y))
print('total',*totals)
missing=[]
author=[]
for file in sorted(os.listdir(root+'PYZ-00.pyz_extracted')):
    if not file.endswith('.pyc'):continue
    c=load(root+'PYZ-00.pyz_extracted/'+file)
    if '__author__' in c.co_names and 'P.Q.Ruan' in c.co_consts:
        author.append(file[:-4])
        if file[:-4] not in names:missing.append(file[:-4])
print('author',len(author),'missing',len(missing),missing)
print('other data',sorted(set('data01 data02 headMap headMapSift narrowHashmap statusHashmap'.split())-names))
