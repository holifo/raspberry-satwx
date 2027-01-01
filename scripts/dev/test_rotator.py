#!/usr/bin/env python3
'''Tests of scripts/tools/rotator.py (the same file in Raspberry-SatWX and Raspberry-Downlink).

  python3 scripts/dev/test_rotator.py [-v]

The geometry and the clash rule always; with Hamlib's rotctld on PATH also the real protocol
against its dummy rotator (model 1): goto, status, stop, park, a peer's plan over HTTP and one
pass followed (replayed from a fixed TLE with ROTATOR_TEST_SHIFT).
'''
import http.server
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'tools'))
import rotator  # noqa: E402

VERBOSE = '-v' in sys.argv
FAILS = []
TLE = '''METEOR-M2 3
1 57166U 23091A   26184.68036579  .00000027  00000+0  30645-4 0  9995
2 57166  98.6079 239.3206 0005025 116.1939 243.9757 14.24048310156863
'''


def check(ok, what):
  if not ok:
    FAILS.append(what)
    print('FAIL', what)
  elif VERBOSE:
    print('ok  ', what)


def cfg(**kw):
  c = rotator.Config()
  c.az_min, c.az_max, c.el_max, c.offset = 0, 360, 90, 0
  c.lead, c.tolerance, c.park, c.park_after = 60, 2, (0.0, 0.0), True
  c.lat, c.lon, c.alt, c.peer, c.project = 36.1, 28.08, 125, '', 'satwx'
  c.enable, c.sats = True, set()
  for k, v in kw.items():
    setattr(c, k, v)
  return c


def test_geometry():
  east = [(i, 60 + i * 2, 10 + i * 5) for i in range(10)]          # 60..78°, never crosses north
  mode, mv = rotator.plan_moves(east, cfg())
  check(mode == 'normal' and abs(mv[0][1] - 60) < 1e-6, 'a pass in the east: normal, as it is')
  north = [(i, (340 + i * 5) % 360, 30) for i in range(10)]        # 340 -> 25° across north
  mode, mv = rotator.plan_moves(north, cfg())
  check(mode == 'jump', 'across north on a 0-360 rotator without flip: one swing (%s)' % mode)
  check(all(0 <= m[1] <= 360 for m in mv), 'the swing stays within the limits')
  mode, mv = rotator.plan_moves(north, cfg(az_min=-180, az_max=540))
  check(mode == 'normal' and max(m[1] for m in mv) - min(m[1] for m in mv) < 50,
        'across north with overlap (-180..540): smooth, no swing')
  mode, mv = rotator.plan_moves(north, cfg(el_max=180))
  check(mode == 'flip' and all(m[2] >= 90 for m in mv) and all(0 <= m[1] <= 360 for m in mv),
        'across north with 180° elevation: flipped over the top')
  check(rotator.from_rotator(cfg(), 160 + 180, 150) == (160.0, 30.0), 'a flipped reading reads back true')
  mode, mv = rotator.plan_moves(east, cfg(offset=10))
  check(abs(mv[0][1] - 70) < 1e-6 and rotator.from_rotator(cfg(offset=10), 70, 20)[0] == 60.0,
        'the azimuth offset is added going out and taken off coming back')
  mv = [(0, 350.0, 10.0), (10, 10.0, 20.0)]
  check(rotator.at(mv, 5)[0] in (350.0, 10.0), 'a swing is not interpolated through the middle')
  check(abs(rotator.at([(0, 10.0, 0.0), (10, 30.0, 20.0)], 5)[0] - 20) < 1e-6, 'interpolated between points')
  check(rotator.to_rotator(cfg(), -10, 95) == (350.0, 90.0), 'by hand: wrapped azimuth, capped elevation')


def test_dish():
  # a narrow dish (HRPT): elevation correction, distance on the sky, the sun, a lead and a finer step
  c = cfg(el_offset=2)
  check(rotator.to_rotator(c, 100, 30) == (100.0, 32.0) and rotator.from_rotator(c, 100, 32) == (100.0, 30.0),
        'the elevation correction goes out and comes back')
  mode, mv = rotator.plan_moves([(0, 60, 10), (1, 61, 12)], c)
  check(abs(mv[0][2] - 12) < 1e-6, 'a pass is followed with the elevation correction')
  check(abs(rotator.apart(0, 0, 90, 0) - 90) < 1e-6 and abs(rotator.apart(10, 60, 20, 60) - 5.0) < 0.1,
        'the distance on the sky: 10 degrees of azimuth at 60 up are 5')
  try:
    import ephem  # noqa: F401
  except ImportError:
    print('  (sun left out: no ephem)')
    return
  keep = rotator.now
  try:
    rotator.now = lambda: 1782035400                                 # 21/06/2026 09:50 UTC
    az, el = rotator.sun_now(cfg())
    check(70 < el < 78 and 120 < az < 180, 'the midsummer sun before noon, high in the south-east (%.1f, %.1f)' % (az, el))
    rotator.now = lambda: 1782075600                                 # 21:00 UTC
    check(rotator.cmd_sun(cfg()).get('error') == 'sun_down', 'no pointing at a sun below the horizon')
  finally:
    rotator.now = keep


def p(project, sat, start, dur, elev, lead=60):
  return {'project': project, 'sat': sat, 'start': start, 'end': start + dur, 'max_elev': elev, 'lead': lead}


def test_rule():
  a = p('satwx', 'METEOR-M2 3', 1000, 600, 40)
  b = p('downlink', 'ISS', 1300, 500, 70)
  c = p('downlink', 'SO-50', 3000, 600, 20)
  d = decide = rotator.decide([a, b, c])
  check([x['use'] for x in d] == ['clash', 'track', 'track'], 'the higher of two overlapping passes wins')
  check(d[0]['by']['sat'] == 'ISS', 'the loser names the winner')
  e = p('satwx', 'METEOR-M2 4', 1650, 600, 70)                     # same height as b, overlapping it
  d = rotator.decide([b, e])
  check([x['use'] for x in d] == ['track', 'clash'], 'same height: the earlier start wins')
  f = p('satwx', 'METEOR-M2 4', 1000, 600, 70)                     # same start and height as g
  g = p('downlink', 'AO-91', 1000, 600, 70)
  d1, d2 = rotator.decide([f, g]), rotator.decide([g, f])
  check(sorted(x['use'] for x in d1) == ['clash', 'track'] and
        {x['sat']: x['use'] for x in d1} == {x['sat']: x['use'] for x in d2},
        'a full tie still has one winner, whatever the order')
  h = p('satwx', 'METEOR-M2 3', 1000 + 600 + 30 + 60, 600, 10)     # starts (with lead) as a ends + settle
  check(rotator.winner(h, [a, h]) is None, 'back to back passes do not clash')
  # both stations decide alone: each sees the other's list; never both "track"
  for one, two in ((a, b), (e, b), (f, g)):
    w1 = rotator.winner(one, [one, two]) is None
    w2 = rotator.winner(two, [one, two]) is None
    check(w1 != w2, 'exactly one of %s / %s gets it' % (one['sat'], two['sat']))


def test_handover():
  '''Passes in a row that share less than a minute both get the rotator (public discussion #15).'''
  def q(*a, **k):
    return dict(p(*a, **k), handover=True)
  a, b = q('downlink', 'UMKA-1', 1000, 600, 30), q('downlink', 'MONITOR-4', 1590, 600, 60)
  for order in ([a, b], [b, a]):
    d = {x['sat']: x for x in rotator.decide(order)}
    check(d['UMKA-1']['use'] == 'track' and d['MONITOR-4']['use'] == 'track', '10 s shared: both are followed')
    check('after' not in d['UMKA-1'] and d['MONITOR-4']['after']['sat'] == 'UMKA-1', 'the second takes over from the first')
  check(rotator.before(q('downlink', 'MONITOR-4', 1620, 600, 60), [a])['end'] == 1600, 'a gap shorter than the lead: the first keeps it to its end')
  check([x['use'] for x in rotator.decide([a, q('downlink', 'MONITOR-4', 1541, 600, 60)])] == ['track', 'track'], '59 s shared: both')
  check([x['use'] for x in rotator.decide([a, q('downlink', 'MONITOR-4', 1540, 600, 60)])] == ['clash', 'track'], '60 s shared: the higher one')
  check([x['use'] for x in rotator.decide([a, q('downlink', 'MONITOR-4', 1560, 30, 60)])] == ['clash', 'track'], 'one inside the other: the higher one')
  old = p('satwx', 'METEOR-M2 3', 1590, 600, 60)                   # a peer that doesn't know the rule
  check([x['use'] for x in rotator.decide([a, old])] == ['clash', 'track'], 'a peer without the rule: the higher one, as it thinks')
  c = q('satwx', 'METEOR-M2 4', 900, 400, 80)                      # beats a, so b has nobody to wait for
  d = {x['sat']: x for x in rotator.decide([a, b, c])}
  check(d['UMKA-1']['use'] == 'clash' and 'after' not in d['MONITOR-4'], 'no waiting for a pass that lost')


def test_sats():
  '''ROTATOR_SATS: only the satellites on the list use the rotator (public issue #13).'''
  every, some = cfg(), cfg(sats=rotator.sat_list('meteor-m2-3, SO-50'))
  check(rotator.uses(every, 'ISS'), 'an empty list: every satellite')
  check(rotator.uses(some, 'METEOR-M2 3') and rotator.uses(some, 'SO-50') and not rotator.uses(some, 'ISS'),
        'a list: only those on it, spaces as dashes, any case')
  tmp = tempfile.mkdtemp()
  t = int(time.time())
  db = os.path.join(tmp, 'panel.db')
  make_db(db, [('ISS', t + 1000, t + 1600, 80), ('SO-50', t + 1200, t + 1900, 30)])
  c = cfg(db=db, sats=some.sats, status_dir=tmp)
  got = {x['sat']: x['use'] for x in rotator.cmd_plan(c)['passes']}
  check(got == {'ISS': 'off', 'SO-50': 'track'},
        'a higher pass of a satellite off the list does not take the rotator (%s)' % got)
  got = {x['sat']: x['use'] for x in rotator.cmd_plan(cfg(db=db))['passes']}
  check(got == {'ISS': 'track', 'SO-50': 'clash'}, 'without a list the higher pass wins (%s)' % got)
  check([x['sat'] for x in rotator.own_passes(c, t, t + 7200)] == ['SO-50'],
        'the pass that decides about parking is one that uses the rotator')
  check(rotator.cmd_track(c, tle_path, 'ISS', t + 1000, t + 1600) == 0 and not rotator.read_status(c),
        'a job left for a satellite off the list does nothing')
  shutil.rmtree(tmp, ignore_errors=True)


def free_port():
  s = socket.socket()
  s.bind(('127.0.0.1', 0))
  port = s.getsockname()[1]
  s.close()
  return port


class Peer(http.server.BaseHTTPRequestHandler):
  plan = {}

  def do_GET(self):
    body = json.dumps(Peer.plan).encode() if self.path == '/rotator/plan' else b'{}'
    self.send_response(200 if self.path == '/rotator/plan' else 404)
    self.send_header('Content-Type', 'application/json')
    self.end_headers()
    self.wfile.write(body)

  def log_message(self, *a):
    pass


def make_db(path, passes):
  db = sqlite3.connect(path)
  db.execute('CREATE TABLE predict_passes (sat_name text, pass_start int, pass_end int, max_elev int, is_active int)')
  for sat, s, e, el in passes:
    db.execute('INSERT INTO predict_passes VALUES (?, ?, ?, ?, 1)', (sat, s, e, el))
  db.commit()
  db.close()


def next_pass(c):
  '''A real pass of the fixture's satellite a day after its TLE epoch: (rise, set, max elev).'''
  import datetime
  import ephem
  body = rotator.sat_body(tle_path, 'METEOR-M2 3')
  obs = ephem.Observer()
  obs.lat, obs.lon, obs.elevation, obs.pressure = str(c.lat), str(c.lon), c.alt, 0
  obs.date = ephem.Date('2026/07/04 00:00:00')
  while True:
    r = obs.next_pass(body)
    rise, top_el, sett = r[0], r[3], r[4]
    if top_el and float(top_el) * 57.3 > 30:
      def ep(d):
        return int(d.datetime().replace(tzinfo=datetime.timezone.utc).timestamp())
      return ep(rise), ep(sett), round(float(top_el) * 57.2958)
    obs.date = sett + ephem.minute


def test_live():
  if not shutil.which('rotctld'):
    print('test_rotator: rotctld not on PATH, the live part skipped')
    return
  port = free_port()
  daemon = subprocess.Popen(['rotctld', '-m', '1', '-T', '127.0.0.1', '-t', str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
  peer_port = free_port()
  srv = http.server.HTTPServer(('127.0.0.1', peer_port), Peer)
  threading.Thread(target=srv.serve_forever, daemon=True).start()
  try:
    time.sleep(0.8)
    tmp = tempfile.mkdtemp()
    c = cfg(host='127.0.0.1', port=port, status_dir=tmp, db=os.path.join(tmp, 'panel.db'),
            peer='http://127.0.0.1:%d' % peer_port)
    out = rotator.cmd_goto(c, 30, 20)
    check(out.get('ok'), 'goto answered by rotctld')
    time.sleep(2)
    st = rotator.cmd_status(c)
    check(st['connected'] and st['az'] > 0, 'status reads a moving position (%s)' % st.get('az'))
    check(rotator.cmd_stop(c).get('ok'), 'stop')
    check(rotator.cmd_goto(c, 10, 120).get('error') == 'range', 'an elevation over 90 is refused')
    bad = cfg(host='127.0.0.1', port=free_port())
    check(rotator.cmd_goto(bad, 10, 10).get('error') == 'rotctld', 'no rotctld: a clear error, no hang')

    # one real pass, replayed; the peer has a lower pass at the same time (it loses)
    rise, sett, top = next_pass(c)
    end = rise + 40
    make_db(c.db, [('METEOR-M2 3', rise, sett, top)])
    Peer.plan = {'project': 'downlink', 'rotator': True,
                 'passes': [{'sat': 'SO-50', 'start': rise + 20, 'end': rise + 500, 'max_elev': top - 5, 'lead': 60}]}
    rotator.SHIFT = rise - 2 - time.time()
    plan = rotator.cmd_plan(cfg(**dict(c.__dict__)), hours=2)
    rotator.SHIFT = 0
    uses = {x['sat']: x['use'] for x in plan['passes']}
    check(uses == {'METEOR-M2 3': 'track', 'SO-50': 'clash'}, 'plan with the peer: %s' % uses)
    c.lead = 3
    env = dict(os.environ, ROTATOR_TEST_SHIFT=str(rise - 2 - time.time()), ROTATOR_ENABLE='true',
               ROTATOR_HOST='127.0.0.1', ROTATOR_PORT=str(port), ROTATOR_LEAD='3', ROTATOR_PEER=c.peer,
               ROTATOR_PARK='90 0', LAT=str(c.lat), LON=str(c.lon), ALT=str(c.alt), DB_FILE=c.db,
               STATUS_DIR=tmp, PROJECT='satwx', ROTATOR_EL_MAX='90')
    t0 = time.time()
    seen, lag = set(), []
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, 'scripts', 'tools', 'rotator.py'), 'track',
                             tle_path, 'METEOR-M2 3', str(rise), str(end)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    while proc.poll() is None and time.time() - t0 < 120:
      st = rotator.read_status(c)
      if st.get('state'):
        seen.add(st['state'])
      if st.get('state') == 'tracking' and 'az' in st:
        d = abs((st['az'] - st['taz'] + 180) % 360 - 180)
        lag.append(max(d, abs(st['el'] - st['tel'])))
      time.sleep(0.5)
    err = proc.stderr.read()
    check(proc.returncode == 0, 'the tracker ended well (%s)' % err.strip().splitlines()[-1:])
    check({'pointing', 'tracking'} <= seen, 'it pointed early, then followed (%s)' % sorted(seen))
    check(lag and min(lag[-5:]) < 5, 'the antenna keeps up with the satellite (last errors %s)' % [round(x, 1) for x in lag[-5:]])
    st = rotator.read_status(c)
    check(st.get('state') == 'parked' and st.get('track'), 'parked afterwards, with the track for the panel')
    check(st.get('mode') in ('normal', 'jump', 'flip'), 'the mode is recorded (%s)' % st.get('mode'))

    # two passes in a row that share 6 s: one tracker each, the second takes over, parks at the end
    s2, sat2 = rise + 14, 'METEOR-M2 9'
    with open(tle_path) as f:
      both = f.read()
    tle2 = os.path.join(tmp, 'two.tle')
    with open(tle2, 'w') as f:
      f.write(both + both.replace('METEOR-M2 3', sat2))
    make_db(c.db + '3', [('METEOR-M2 3', rise, rise + 20, 30), (sat2, s2, s2 + 20, 60)])
    env3 = dict(env, DB_FILE=c.db + '3', ROTATOR_PEER='', ROTATOR_TEST_SHIFT=str(rise - 2 - time.time()))
    procs = [subprocess.Popen([sys.executable, os.path.join(ROOT, 'scripts', 'tools', 'rotator.py'), 'track', tle2, n,
                               str(s), str(s + 20)], env=env3, stderr=subprocess.PIPE, text=True)
             for n, s in (('METEOR-M2 3', rise), (sat2, s2))]
    seq, t0 = [], time.time()
    while any(x.poll() is None for x in procs) and time.time() - t0 < 90:
      st = rotator.read_status(c)
      if st.get('start') in (rise, s2) and (not seq or seq[-1] != (st['sat'], st['state'])):
        seq.append((st['sat'], st['state']))
      time.sleep(0.2)
    errs = [x.stderr.read() for x in procs]
    names = [s[0] for s in seq]
    check(('METEOR-M2 3', 'tracking') in seq and (sat2, 'tracking') in seq, 'both passes were followed (%s)' % seq)
    check(names == sorted(names), 'one after the other, never mixed (%s)' % seq)
    check('parking' not in errs[0] and 'parking' in errs[1], 'parked only after the second')
    st = rotator.read_status(c)
    check((st.get('sat'), st.get('state')) == (sat2, 'parked'), 'parked at the end (%s)' % st.get('state'))

    # the same pass when the peer's is higher: no tracking at all
    Peer.plan['passes'][0]['max_elev'] = top + 5
    env['ROTATOR_TEST_SHIFT'] = str(rise - 2 - time.time())
    proc = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'tools', 'rotator.py'), 'track',
                           tle_path, 'METEOR-M2 3', str(rise), str(end)], env=env,
                          capture_output=True, text=True, timeout=60)
    st = rotator.read_status(c)
    check(st.get('state') == 'clash' and st.get('by', {}).get('sat') == 'SO-50',
          'a higher pass of the peer takes the rotator (%s)' % st.get('state'))
    # a pass deleted from the schedule is not followed
    make_db(c.db + '2', [])
    env2 = dict(env, DB_FILE=c.db + '2', ROTATOR_TEST_SHIFT=str(rise - 2 - time.time()))
    proc = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'tools', 'rotator.py'), 'track',
                           tle_path, 'METEOR-M2 3', str(rise), str(end)], env=env2,
                          capture_output=True, text=True, timeout=60)
    check('no longer scheduled' in proc.stderr, 'a deleted pass is not followed')
    shutil.rmtree(tmp, ignore_errors=True)
  finally:
    daemon.terminate()
    srv.shutdown()


if __name__ == '__main__':
  tmpd = tempfile.mkdtemp()
  tle_path = os.path.join(tmpd, 'test.tle')
  with open(tle_path, 'w') as f:
    f.write(TLE)
  test_geometry()
  test_dish()
  test_rule()
  test_handover()
  test_sats()
  test_live()
  shutil.rmtree(tmpd, ignore_errors=True)
  print('rotator tests: %d failures' % len(FAILS))
  sys.exit(1 if FAILS else 0)
