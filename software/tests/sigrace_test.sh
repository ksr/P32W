#!/bin/sh
# sigrace_test.sh -- the signal race of D165, made to happen. sigrace.c sends
# itself SIGTERM; as the kernel's issig() takes it (between its load of
# p->sig and its store of the bit cleared), p32emu -Xkey puts ^C on the
# console, so the terminal's interrupt posts SIGINT right there. With the
# pick-and-clear under splhi the interrupt waits, and both signals arrive
# ("term 1 int 1"); without, issig's store puts back the old word and
# SIGINT is lost ("term 1 int 0"). The place is found in the kernel as built
# (kernel/unix.map, unix.bin): in issig, the first lw rX, 0(rY) followed by
# an and into rX and sw rX, 0(rY); the byte arrives as the instruction after
# that lw is about to run.
#
#   sh sigrace_test.sh        (prints the program's line; status 0 if "term 1 int 1")
cd "$(dirname "$0")"
R=../..
at=$(python3 -I - "$R" <<'PY'
import sys, re
root = sys.argv[1]
for d in ('tools/p32dbg', 'microcode', 'tools'):
    sys.path.insert(0, root + '/' + d)
import debugger
m = open(root + '/kernel/unix.map').read()
syms = sorted((int(a, 16), n) for a, n in re.findall(r'^([0-9A-F]{8})\s+(\w+)$', m, re.M))
start = dict((n, a) for a, n in syms)['issig']
end = min(a for a, n in syms if a > start)
b = open(root + '/kernel/unix.bin', 'rb').read()
def ins(pc):
    o = pc - 0x100000
    t = debugger.disasm(pc, int.from_bytes(b[o:o + 4], 'little'), int.from_bytes(b[o + 4:o + 8], 'little'))
    return t[0] if isinstance(t, tuple) else t
code = [(pc, ins(pc)) for pc in range(start, end, 4)]
for i, (pc, t) in enumerate(code):
    m1 = re.match(r'lw (r\d+), 0\((r\d+)\)$', t)
    if not m1:
        continue
    x, y = m1.groups()
    rest = [u for _, u in code[i + 1:i + 8]]
    if any(re.match(r'and %s, ' % x, u) for u in rest) and 'sw %s, 0(%s)' % (x, y) in rest:
        print('0x%08X' % (pc + 4))
        break
PY
)
[ -n "$at" ] || { echo "sigrace: issig's load and store of p->sig not found"; exit 2; }
out=$(EMUFLAGS="-Xkey $at:3" sh run_session.sh sigrace | grep '^term ')
echo "${out:-no output} (the ^C at $at)"
[ "$out" = "term 1 int 1" ]
