#!/usr/bin/env python3
"""Driver: run glbs_extras_refresh refresh() per-file in dry-run, catching each
file's SystemExit so one refusing room doesn't stop the corpus scan."""
import sys, glob, os
sys.path.insert(0, '/home/z/w93g-tree/tools')
import glbs_extras_refresh as R

dirs = sys.argv[1:] or ['glbs_all', 'glbs_anim', 'glbs_v33', 'glbs']
base = '/home/z/w93g-tree'
ok = stale = fail = 0
failures = []
stale_rooms = []
for d in dirs:
    for path in sorted(glob.glob(os.path.join(base, d, '*.glb'))):
        import io, contextlib
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                R.refresh(path, False, True, False, False, False, False, False)
            ok += 1
            out = buf.getvalue()
            if 'nothing stale' not in out:
                stale_rooms.append((path, out.strip()))
        except SystemExit as e:
            fail += 1
            failures.append((path, str(e)))
        except Exception as e:
            fail += 1
            failures.append((path, f'{type(e).__name__}: {e}'))
print(f'OK(no-change-needed): {ok}  REFUSED/FAILED: {fail}')
for p, m in failures:
    print(f'FAIL {os.path.relpath(p, base)}: {m[:200]}')
print('--- rooms with intended changes:')
for p, out in stale_rooms:
    print(os.path.relpath(p, base))
    for line in out.splitlines():
        print('   ', line[:180])
