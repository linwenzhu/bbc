from check import *
import subprocess
folder=Path('work/backup')
folder.mkdir(exist_ok=True)
for n in 'sample errors consts unlimitedPool advancedSetting FGObattle BBchannelUI'.split():
    p=Path('work/sample.pyc') if n=='sample' else (root if n=='BBchannelUI' else pyz)/(n+'.pyc')
    try:
        r=subprocess.run(['work/pycdc',str(p)],capture_output=True,timeout=30)
        (folder/(n+'.py')).write_bytes(r.stdout)
        (folder/(n+'.log')).write_bytes(r.stderr)
        print(n,r.returncode,len(r.stdout),len(r.stderr),r.stderr[:100],flush=True)
    except subprocess.TimeoutExpired: print(n,'FAIL timeout')
