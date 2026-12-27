"""CPython 3.6 static compiler. Never import, evaluate or run the input."""
import dis
import json
import marshal
import py_compile
import sys
import textwrap


def children(code):
    return [item for item in code.co_consts if isinstance(item, type(code))]


def walk(code, path=''):
    yield path, code
    for sub in children(code):
        yield from walk(sub, path + '.' + sub.co_name)


def constant(value):
    if isinstance(value, type(walk.__code__)):
        return ('code', value.co_name)
    if isinstance(value, tuple):
        return ('tuple', tuple(map(constant, value)))
    if isinstance(value, frozenset):
        return ('frozenset', frozenset(map(constant, value)))
    return type(value).__name__, repr(value)


def fingerprint(code):
    return (code.co_argcount, code.co_kwonlyargcount, code.co_flags,
            code.co_code, code.co_names, code.co_varnames, code.co_freevars,
            code.co_cellvars, tuple(map(constant, code.co_consts)))


def jumps(code):
    return tuple((i.offset, i.opname, i.argval) for i in dis.get_instructions(code)
                 if i.opcode in dis.hasjabs or i.opcode in dis.hasjrel)


def read_pyc(path):
    with open(path, 'rb') as stream:
        if stream.read(4) != b'\x33\x0d\x0d\x0a':
            raise ValueError('Expected Python 3.6 magic 3379')
        stream.read(8)
        code = marshal.load(stream)
        if not isinstance(code, type(walk.__code__)) or stream.read(1):
            raise ValueError('Invalid code object or trailing data')
        return code


def wrapped(code, body):
    # Recreate only the lexical context. Defaults and decorators are not tested.
    if not code.co_flags & 1:
        source = 'class ' + code.co_name + ':\n' + textwrap.indent(body, '    ')
        return children(compile(source, '<static>', 'exec', dont_inherit=True))[0]
    if code.co_kwonlyargcount or code.co_flags & 12:
        raise ValueError('Unsupported argument layout')
    args = ', '.join(code.co_varnames[:code.co_argcount])
    source = 'def ' + code.co_name + '(' + args + '):\n' + textwrap.indent(body, '    ')
    if code.co_flags & 16:
        outer = 'def outer(' + ', '.join(code.co_freevars) + '):\n'
        source = outer + textwrap.indent(source, '    ')
    result = children(compile(source, '<static>', 'exec', dont_inherit=True))[0]
    return children(result)[0] if code.co_flags & 16 else result


def compare(path, key):
    original = read_pyc(path)
    if key:
        original = dict(walk(original))['.' + key]
    body = sys.stdin.read()
    try:
        restored = wrapped(original, body) if key else compile(
            body, '<static>', 'exec', dont_inherit=True)
    except SyntaxError as error:
        return {'compile': 'FAIL', 'line': error.lineno, 'error': error.msg}
    left, right = list(walk(original)), list(walk(restored))
    result = {'compile': 'PASS', 'objects': len(left), 'restored': len(right)}
    for name, fn in [('match', fingerprint), ('jumps', jumps)]:
        from collections import Counter
        a = Counter((k, fn(c)) for k, c in left)
        b = Counter((k, fn(c)) for k, c in right)
        result[name] = sum((a & b).values())
    result['root_match'] = fingerprint(original) == fingerprint(restored)
    fields = ('args', 'kwonly', 'flags', 'instructions', 'names', 'locals',
              'freevars', 'cellvars', 'constants')
    result['differences'] = [field for field, a, b in
                             zip(fields, fingerprint(original), fingerprint(restored)) if a != b]
    return result


if __name__ == '__main__':
    if sys.version_info[:3] != (3, 6, 15):
        sys.exit('Expected CPython 3.6.15')
    if sys.argv[1] == 'build':
        py_compile.compile(sys.argv[2], cfile=sys.argv[3], doraise=True)
    elif sys.argv[1] == 'compare':
        print(json.dumps(compare(sys.argv[2], sys.argv[3])))
    else:
        sys.exit('Expected build or compare')
