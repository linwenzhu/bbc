from check import *
from collections import Counter
import json
opc=xdis.get_opcode_module((3,6))
def objects(c,path=''):
    yield path or '<module>',c
    for sub in c.co_consts:
        if xdis.iscode(sub): yield from objects(sub,path+'.'+sub.co_name if path else sub.co_name)
def get(name):
    return xdis.load_module(str((root if name=='BBchannelUI' else pyz)/(name+'.pyc')))[3]
def instructions(c):
    return list(xdis.Bytecode(c,opc))
def inventory():
    for name in core+'consts bbcmd errors baseWindow scrollFrame tipbar shortcutKey keyboardListener systray audio lddevice assistTag assistReport'.split():
        c=get(name)
        obj=list(objects(c))
        imps=sorted(set(i.argval for _,f in obj for i in instructions(f) if i.opname=='IMPORT_NAME'))
        print(name,len(obj),len(c.co_code),' '.join(imps))
        print(' '.join(k for k,f in obj if '.' not in k)[:380])
    for p in sorted(Path('work/input/BBchannel/strategy').glob('*.json')):
        d=json.loads(p.read_bytes())
        for record in d:
            assert isinstance(record['tag'],str)
            assert set(('card1','card2','card3','breakpoint','colorFirst'))<=record['strategy'].keys()
            for k in ('card1','card2','card3'):
                assert set(('type','cards','criticalStar','more_or_less'))<=record['strategy'][k].keys()
        print(p.name,len(d),list(d[0]),list(d[0]['strategy']))
if __name__=='__main__':inventory()
