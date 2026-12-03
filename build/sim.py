import importlib.util, os, time, threading
from unittest import mock
os.environ['SIRI_REMOTE_DATA'] = '/home/christopher/Work/opencode-voice/build/sim-data'
s = importlib.util.spec_from_file_location('remote', '/home/christopher/git/chriopter/omarchy-siriremote/src/remote.py')
r = importlib.util.module_from_spec(s); s.loader.exec_module(r)
r.publish = lambda **k: print('publish', k)
m = r.VMouse.__new__(r.VMouse)
m.tap_max, m.multi_s, m.hold_s = .35, .4, .5
m._lock, m._back_timer, m.cursor = threading.RLock(), None, False
m.pressed, m.guard_until = False, 0.
m._ev = lambda t, c, v: print('ev', t, c, v) if t == 1 else None
m.set_cursor = lambda on: (setattr(m, 'cursor', on), print('CURSOR', on))
print('profile', m.ring_profile())
# a remote repeats its report while a button is held
for i in range(3): m.keys(['menu']); time.sleep(.03)
m.keys([]); time.sleep(.12)
for i in range(3): m.keys(['menu']); time.sleep(.03)
m.keys([]); time.sleep(.6)
print('cursor now', m.cursor)
