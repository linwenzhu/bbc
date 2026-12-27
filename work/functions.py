from arch import *
from uncompyle6.main import decompile
import ast, textwrap
selections={'BBchannelUI':['BBchannelWindow.startBB','Start.startScript.run','OperateSettingBtn.saveOperateOrder'],
            'FGObattle':['Battle.run','Battle.fight','Battle.pickCardsByStrategy','Battle.argsInit'],
            'advancedSetting':['LoadStrategy.load','LoadStrategy.load.load','LoadStrategy.load.window']}
for name,keys in selections.items():
    for key,code in objects(get(name)):
        if key not in keys:continue
        out=io.StringIO()
        try:
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                decompile(code,bytecode_version=(3,6),out=out,magic_int=3379)
            body=out.getvalue()
            args=', '.join(code.co_varnames[:code.co_argcount])
            source='def checked('+args+'):\n'+textwrap.indent(body,'    ')
            path=Path('work')/(key+'.txt')
            path.write_text(source)
            tree=ast.parse(source,feature_version=(3,6))
            compile(tree,'<static>','exec')
            print('PASS',key,len(code.co_code),len(body.splitlines()),flush=True)
        except Exception as exc: print('FAIL',key,type(exc).__name__,str(exc)[:100],flush=True)
