"""Observe Python sources imported by a registered isolated command.

This is execution provenance, not coverage or proof of scientific validity.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys


def main():
    args = sys.argv[1:]
    entry = None
    try:
        if args[0] == '-m':
            sys.path.insert(0, str(Path.cwd()))
            sys.argv = args[1:]
            runpy.run_module(args[1], run_name='__main__', alter_sys=True)
        elif args[0] == '-c':
            sys.path.insert(0, str(Path.cwd()))
            sys.argv = ['-c', *args[2:]]
            exec(compile(args[1], '<registered-command>', 'exec'), {'__name__': '__main__'})
        else:
            entry = Path(args[0]).resolve()
            sys.argv = args
            sys.path.insert(0, str(entry.parent))
            runpy.run_path(str(entry), run_name='__main__')
    finally:
        paths = {getattr(m, '__file__', None) for m in tuple(sys.modules.values())}
        if entry:
            paths.add(str(entry))
        files = {}
        for name in paths:
            if not name:
                continue
            path = Path(name).resolve()
            if path.is_relative_to('/workspace') and path.suffix == '.py' and path.is_file():
                files[str(path.relative_to('/workspace'))] = hashlib.sha256(path.read_bytes()).hexdigest()
        Path('/output/execution-source.json').write_text(json.dumps({
            'schema': 'research-loaded-sources/v1', 'files': files,
            'meaning': 'Observed imported Python modules and entry point; not line coverage or all file dependencies.'
        }, sort_keys=True))


if __name__ == '__main__':
    main()
