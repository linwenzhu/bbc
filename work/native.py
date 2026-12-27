import marshal, os, sys, ast, py_compile
py_compile.compile('work/sample.py', cfile='work/sample.pyc', doraise=True)
print(sys.version)
n=0
for directory, _, files in os.walk('work/extract'):
    for name in files:
        if name.endswith('.pyc'):
            with open(os.path.join(directory,name),'rb') as f:
                assert f.read(4)==b'\x33\x0d\x0d\x0a'
                f.read(8)
                code=marshal.load(f)
                assert isinstance(code,type(compile('','', 'exec'))) and not f.read(1),name
                n+=1
print('PASS marshal',n)
for name in sorted(os.listdir('work/results')):
    if not name.endswith('.py'): continue
    try:
        tree=ast.parse(open('work/results/'+name,encoding='utf-8').read())
        print(name,'PASS syntax',len(list(ast.walk(tree))))
        if name=='sample.py':
            assert ast.dump(tree)==ast.dump(ast.parse(open('work/sample.py').read()))
            print('PASS sample AST')
    except Exception as e: print(name,'FAIL',e)
