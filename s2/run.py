"""Bounded static tests. Only sanitized measurements are written to stdout."""
import argparse
import contextlib
import hashlib
import importlib.metadata
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
NATIVE = HERE / 'native36.py'
ORIGINAL = {
    'BBchannelUI': ['BBchannelWindow.startBB', 'Start.startScript.run',
                    'OperateSettingBtn.saveOperateOrder'],
    'FGObattle': ['Battle.run', 'Battle.fight', 'Battle.pickCardsByStrategy',
                  'Battle.argsInit'],
    'advancedSetting': ['LoadStrategy.load', 'LoadStrategy.load.load',
                        'LoadStrategy.load.window'],
}
EXTRA = {
    'BBchannelUI': ['Skill.click.servantSkillPop', 'Skill.click.masterSkillPop',
                    'Servant.setAssistMode'],
    'unlimitedPool': ['DrawFinish'],
    'errors': ['UserStop'],
    'consts': ['<module>'],
    'device': ['FGOdevice.getOffset.calc', 'FGOdevice.snapshot'],
    'imageRecognition': ['Template.match', 'Template.findBest', 'exist', 'wait'],
    'FGObattle': ['Battle.useSkill', 'Battle.useSkill.checkCondition'],
}


def emit(**values):
    print(json.dumps(values, ensure_ascii=False), flush=True)


def command(args, seconds=5, data=None):
    return subprocess.run(args, input=data, text=True, encoding='utf8',
                          capture_output=True, timeout=seconds)


def worker(path, key):
    import xdis
    from uncompyle6.main import decompile
    sys.path.insert(0, str(HERE.parent / 'work'))
    from arch import objects
    code = dict(objects(xdis.load_module(path)[3]))[key]
    stream = io.StringIO()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            decompile(code, bytecode_version=(3, 6), out=stream, magic_int=3379)
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        return 1
    print(stream.getvalue(), end='')
    return 0


def probe(py36, path, name, key='', group='sample'):
    start = time.monotonic()
    row = dict(group=group, name=name, key=key)
    try:
        if key:
            cmd = [sys.executable, str(Path(__file__).resolve()), '--worker', str(path), key]
        else:
            cmd = [str(Path(sys.executable).with_name('uncompyle6')), str(path)]
        result = command(cmd, 5)
        body = result.stdout
        row.update(exit=result.returncode, lines=len(body.splitlines()),
                   bytes=len(body.encode('utf8')), stderr_bytes=len(result.stderr.encode('utf8')))
        if result.returncode:
            row.update(tool='FAIL', error=result.stderr.strip().splitlines()[-1][:60]
                       if key and result.stderr.strip() else 'nonzero exit')
        else:
            ok = 'Parse error' not in body and 'Deparsing stopped' not in body
            if not key:
                ok = ok and '# okay decompiling ' in body
            row['tool'] = 'PASS' if ok else 'FAIL'
            if group == 'sample':
                row['markers'] = [s for s in ('lambda: [)', 'return', 'pass')
                                  if any(line.strip() == s or (s == 'lambda: [)' and s in line)
                                         for line in body.splitlines())]
            check = command([py36, '-S', str(NATIVE), 'compare', str(path),
                             '' if key == '<module>' else key], data=body)
            if check.returncode:
                row.update(compile='BLOCKED', error='native comparison failed')
            else:
                row.update(json.loads(check.stdout))
    except subprocess.TimeoutExpired:
        row.update(tool='BLOCKED', error='5 s timeout')
    row['seconds'] = round(time.monotonic() - start, 3)
    emit(**row)


def environment(py36):
    if sys.version_info[:3] != (3, 11, 16):
        sys.exit('BLOCKED: use CPython 3.11.16 for the driver')
    versions = {}
    for line in (HERE / 'requirements.txt').read_text().splitlines():
        package, version = line.split('==')
        try:
            actual = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            sys.exit('BLOCKED: missing package ' + package)
        if actual != version:
            sys.exit('BLOCKED: expected ' + line + ', found ' + actual)
        versions[package] = actual
    if not py36.is_file():
        sys.exit('BLOCKED: missing CPython 3.6.15 binary: ' + str(py36))
    result = command([str(py36), '-V'])
    if result.stdout.strip() != 'Python 3.6.15':
        sys.exit('BLOCKED: expected CPython 3.6.15')
    emit(group='environment', py36=result.stdout.strip(), driver=sys.version.split()[0],
         packages=versions)


def run_samples(py36):
    with tempfile.TemporaryDirectory() as directory:
        for src in sorted((HERE / 'samples').glob('*.py')):
            path = Path(directory) / (src.stem + '.pyc')
            build = command([str(py36), '-S', str(NATIVE), 'build', str(src), str(path)])
            if build.returncode:
                sys.exit('BLOCKED: failed to compile independent sample ' + src.name)
            probe(str(py36), path, src.stem)


def run_local(py36, root):
    sys.path.insert(0, str(HERE.parent / 'work'))
    import arch
    base = root / 'work/extract/BBchannel.exe_extracted'
    pyz = base / 'PYZ-00.pyz_extracted'
    exe = root / 'work/input/BBchannel/dist/BBchannel64/BBchannel.exe'
    paths = {name: (base if name == 'BBchannelUI' else pyz) / (name + '.pyc')
             for name in set(arch.core) | set(EXTRA) | {'bbcmd'}}
    for path in [exe, *paths.values()]:
        if not path.is_file():
            sys.exit('BLOCKED: missing local input: ' + str(path))
    if hashlib.sha256(exe.read_bytes()).hexdigest() != '9ae07a667eb3705a5775bef56c50f9d476aeb5ea5d856022d787d5ff7b20f102':
        sys.exit('BLOCKED: EXE hash mismatch')
    start = time.monotonic()
    verify = command([sys.executable, str(HERE.parent / 'work/check.py')], 30)
    if verify.returncode or 'PYC 1004' not in verify.stdout:
        sys.exit('BLOCKED: archive verification failed, check work/check.py')
    emit(group='archive', result='PASS', seconds=round(time.monotonic()-start, 3),
         summary=verify.stdout.splitlines()[:2])
    import xdis
    for name in sorted(paths):
        tree = list(arch.objects(xdis.load_module(str(paths[name]))[3]))
        funcs = [(k, c) for k, c in tree if c.co_flags & 1 and not c.co_name.startswith('<')]
        emit(group='inventory', name=name, objects=len(tree), signatures=len(funcs),
             nested=sum(bool(c.co_flags & 16) for _, c in funcs))
    for group, selection in [('original', ORIGINAL), ('extra', EXTRA)]:
        for name, keys in selection.items():
            for key in keys:
                probe(str(py36), paths[name], name, key, group)
    for sub in ['verified', 'partial']:
        if not (root / 'outputs/BBchannel-Python' / sub).is_dir():
            sys.exit('BLOCKED: missing previous local outputs/BBchannel-Python/' + sub)
    start = time.monotonic()
    old = command([str(py36), '-S', str(HERE.parent / 'work/verify_delivery.py')], 20)
    if old.returncode:
        sys.exit('BLOCKED: previous delivery check failed')
    emit(group='previous', seconds=round(time.monotonic()-start, 3),
         summary=old.stdout.splitlines())
    previous = root / 'outputs/BBchannel-Python/verified'
    signatures = command([str(py36), '-S', str(HERE.parent / 'work/compare.py'),
                          str(previous)], 20)
    if signatures.returncode:
        sys.exit('BLOCKED: previous signature check failed')
    emit(group='signatures', summary=signatures.stdout.splitlines())


def main():
    if sys.argv[1:2] == ['--worker']:
        return worker(*sys.argv[2:])
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--py36', type=Path)
    parser.add_argument('--samples-only', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    py36 = (args.py36 or root / 'work/Python-3.6.15/python.exe').resolve()
    environment(py36)
    if not args.samples_only:
        import os
        os.chdir(root)
        exe = root / 'work/input/BBchannel/dist/BBchannel64/BBchannel.exe'
        if not exe.is_file():
            sys.exit('BLOCKED: missing local input: ' + str(exe))
    run_samples(py36)
    if not args.samples_only:
        run_local(py36, root)
    return 0


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.exit(main())
