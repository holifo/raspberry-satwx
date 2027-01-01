#!/usr/bin/env python3
"""The RTL-SDR dongles on this station and the role of each.

  rtlsdr_list.py                       list them: index, maker, model, serial (tab-separated)
  rtlsdr_list.py pick WANT METEOR RX   print "<index> <mode>" for the dongle WANT names (its own,
                                       shared with the Meteors, or none: "- none")
  rtlsdr_list.py roles WANT METEOR RX OTHER_ON [GEO_WANT [HRPT_WANT]]
                                       JSON for the web panel's Live log: every dongle with its
                                       index, maker, model, serial and role (meteor, geo,
                                       downlink = Raspberry-Downlink's on the same Pi, or spare);
                                       WANT is that dongle's serial and OTHER_ON true when there
                                       is one; GEO_WANT (geo_sdr_device, * = automatic, - = the
                                       dish is off) adds role geo
  rtlsdr_list.py geo WANT METEOR RX OTHER_WANT OTHER_ON
                                       "<index> <serial> <ok|taken|none>": the dongle for the
                                       geostationary dish (geo_sdr_device WANT, empty = the first
                                       one the Meteors and Raspberry-Downlink don't use); taken =
                                       it is one of theirs ("- - none": no free RTL-SDR)
  rtlsdr_list.py hrpt WANT METEOR RX OTHER_WANT GEO_WANT
                                       "<ok|taken|none> <serial>": the same for the HRPT dish
                                       (hrpt_sdr_device), which the geostationary one's isn't either
  rtlsdr_list.py gain ENTRIES WHICH METEOR RX OTHER_WANT [GEO_WANT]
                                       the sdr_gains gain (dB) for a dongle, or nothing: WHICH is
                                       its index, or meteor / geo (lrit); ENTRIES "meteor=max
                                       lrit=40 00000003=28" (a role, a serial or an index, dB or
                                       max = 49.6); an entry naming the dongle itself wins over
                                       one naming its role
  rtlsdr_list.py holders INDEX          the processes that have that RTL-SDR open, "<pid> <command>"
  rtlsdr_list.py claims SDR_JSON       the dongles this project records with (meteor, geo), as
                                       JSON for Raspberry-Downlink on the same Pi

WANT is an index, a serial number, or part of the serial or of the maker/model text (e.g. "Blog
V4"). METEOR is the index the Meteors record on (meteor_m2_3_sdr_device_id with use_device_string,
else 0); RX is receiver_type: with any other receiver than rtlsdr the Meteors use no RTL-SDR.

The names come from librtlsdr without opening the dongle, so a dongle that is recording is listed
too. SW1_FAKE_RTLSDR="maker|model|serial;..." replaces the hardware (tests).
"""
import ctypes
import ctypes.util
import os
import sys


def devices():
    fake = os.environ.get('SW1_FAKE_RTLSDR')
    if fake is not None:
        return [tuple(d.split('|')) for d in fake.split(';') if d]
    name = ctypes.util.find_library('rtlsdr') or 'librtlsdr.so.0'
    try:
        lib = ctypes.CDLL(name)
    except OSError:
        return []
    lib.rtlsdr_get_device_count.restype = ctypes.c_uint32
    found = []
    for i in range(lib.rtlsdr_get_device_count()):
        m, p, s = (ctypes.create_string_buffer(256) for _ in range(3))
        if lib.rtlsdr_get_device_usb_strings(ctypes.c_uint32(i), m, p, s) != 0:
            m.value = p.value = s.value = b''
        found.append(tuple(x.value.decode(errors='replace').strip() for x in (m, p, s)))
    return found


def usb_nodes(serial):
    """/dev/bus/usb paths of the USB devices with this serial number (sysfs; no opening)."""
    base = '/sys/bus/usb/devices'
    out = []
    try:
        names = os.listdir(base)
    except OSError:
        return out
    for n in names:
        d = os.path.join(base, n)
        try:
            with open(os.path.join(d, 'serial')) as f:
                if f.read().strip() != serial:
                    continue
            with open(os.path.join(d, 'busnum')) as f:
                bus = int(f.read())
            with open(os.path.join(d, 'devnum')) as f:
                dev = int(f.read())
        except (OSError, ValueError):
            continue
        out.append('/dev/bus/usb/%03d/%03d' % (bus, dev))
    return out


def holders(index, devs):
    """The processes that have RTL-SDR #index open, as (pid, command) (v2.23.3): a dongle another
    program holds can't be opened ("usb_claim_interface error -6"). Only processes this user may
    look into are seen; a root one shows as nothing."""
    if index >= len(devs) or not devs[index][2]:
        return []
    nodes = set(usb_nodes(devs[index][2]))
    found = []
    if not nodes:
        return found
    for pid in os.listdir('/proc'):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            fds = os.listdir('/proc/%s/fd' % pid)
        except OSError:
            continue
        for fd in fds:
            try:
                if os.readlink('/proc/%s/fd/%s' % (pid, fd)) in nodes:
                    with open('/proc/%s/cmdline' % pid, 'rb') as f:
                        cmd = f.read().replace(b'\0', b' ').decode(errors='replace').strip()
                    found.append((int(pid), cmd[:160]))
                    break
            except OSError:
                continue
    return found


def resolve(want, devs):
    """The index WANT names, or None."""
    want = want.strip()
    if not want:
        return None
    exact = [i for i, d in enumerate(devs) if d[2] == want]       # a serial first: "00000004"
    if exact:                                                     # is a serial, not index 4
        return exact[0]
    if want.isdigit():                                            # "1" = serial 00000001 too
        num = [i for i, d in enumerate(devs) if (d[2] or '').isdigit() and int(d[2]) == int(want)]
        if num:
            return num[0]
    if want.isdigit() and int(want) < len(devs):
        return int(want)
    low = want.lower()
    for test in (lambda d: d[2] == want,                          # the exact serial
                 lambda d: low in d[2].lower(),                   # part of the serial
                 lambda d: not want.isdigit()                     # part of maker + model
                 and low in (d[0] + ' ' + d[1]).lower()):         # (not "3" in "RTL2838")
        hits = [i for i, d in enumerate(devs) if test(d)]
        if hits:
            return hits[0]
    return None


def meteor_check(want, by_serial, other, devs):
    """The Meteors' RTL-SDR before a pass or in the alerts (v1.6.0): (index, state), state
    ok = the setting names a connected dongle; fallback = it names none, but exactly one other
    dongle is there (not Raspberry-Downlink's), which the pass then uses; none = nothing to use.
    A setting for a dongle that isn't plugged in made SatDump stop with "Could not find a handler
    for source type : rtlsdr" (the owner's passes of 16/12/2026: serial 1 set, serial 777 there)."""
    if not devs:
        return None, 'none'
    want = (want or '').strip()
    if by_serial:
        idx = resolve(want, devs) if want else 0
    else:
        idx = int(want) if want.isdigit() and int(want) < len(devs) else (0 if not want else None)
    if idx is not None and other and devs[idx][2] == other:
        idx = None                    # "1" read as index 1 landed on Raspberry-Downlink's dongle
    if idx is not None:
        return idx, 'ok'
    free = [i for i, d in enumerate(devs) if not (other and d[2] == other)]
    if len(free) == 1:
        return free[0], 'fallback'
    return None, 'none'


def pick(want, meteor, receiver, devs):
    if not devs:
        return None, 'none'
    meteor_idx = meteor if receiver == 'rtlsdr' else None
    idx = resolve(want, devs)
    if want.strip() and idx is None:
        print('"{}" matches no RTL-SDR - choosing one automatically'.format(want),
              file=sys.stderr)
    if idx is None:
        free = [i for i in range(len(devs)) if i != meteor_idx]
        idx = free[0] if free else meteor_idx
    if idx is None:                  # only the Meteors' index, and it is not connected
        return None, 'none'
    return idx, ('shared' if idx == meteor_idx else 'dedicated')


def other_index(other_want, devs):
    """The index of Raspberry-Downlink's dongle (its serial from ~/.ground-station), or None."""
    return resolve(other_want, devs) if other_want else None


def hrpt_pick(want, meteor, receiver, other_want, geo_want, devs):
    """The dongle the HRPT dish uses: (index, ok|taken|none)."""
    used = set()
    if geo_want != '-':
        g, _ = geo_pick('' if geo_want == '*' else geo_want, meteor, receiver, other_want, devs)
        used.add(g)
    return geo_pick('' if want == '*' else want, meteor, receiver, other_want, devs, used)


def geo_pick(want, meteor, receiver, other_want, devs, taken=()):
    """The dongle the geostationary dish uses: (index, ok|taken|none)."""
    used = set(taken)
    if receiver == 'rtlsdr':
        used.add(meteor)
    other = other_index(other_want, devs)
    if other is not None:
        used.add(other)
    idx = resolve(want, devs)
    if want.strip():
        if idx is None:
            return None, 'none'
        return idx, ('taken' if idx in used else 'ok')
    free = [i for i in range(len(devs)) if i not in used]
    return (free[0], 'ok') if free else (None, 'none')


MAX_GAIN = 49.6           # the R820T / R828D's highest gain step


# sdr_gains names: meteor and lrit (geo and dish mean lrit too)
ROLE_ALIAS = {'lrit': 'geo', 'dish': 'geo'}
ROLES = ('meteor', 'geo')


def gain_entry(entries, which, meteor_want, rx, other_want, geo_want, devs):
    """sdr_gains (v2.23.0): the gain set for one dongle, or None. which: an index, or a role."""
    which = ROLE_ALIAS.get(str(which).lower(), which)
    pairs = []
    for e in (entries or '').split():
        k, _, v = e.partition('=')
        k = ROLE_ALIAS.get(k.strip().lower(), k)
        v = v.strip().lower()
        try:
            g = MAX_GAIN if v == 'max' else float(v)
        except ValueError:
            continue
        pairs.append((k.strip().lower(), max(0.0, min(MAX_GAIN, g))))
    if not pairs:
        return None
    meteor = resolve(meteor_want or '0', devs)
    if meteor is None:
        meteor = 0
    roles, idx = set(), None
    if str(which).isdigit():
        idx = int(which)
    else:
        roles.add(str(which))
        if which == 'meteor' and rx == 'rtlsdr':
            idx = meteor
    if idx is not None and devs:
        if rx == 'rtlsdr' and idx == meteor:
            roles.add('meteor')
        if geo_want is not None:
            g, _ = geo_pick(geo_want, meteor, rx, other_want, devs)
            if g == idx:
                roles.add('geo')
    # the dongle itself (its serial, or its index) first, then its roles
    if idx is not None:
        for k, g in pairs:
            if k not in ROLES and devs and resolve(k, devs) == idx:
                return g
    for role in ROLES:
        if role in roles:
            for k, g in pairs:
                if k == role:
                    return g
    return None


def main():
    devs = devices()
    if len(sys.argv) == 1:
        for i, (m, p, s) in enumerate(devs):
            print('{}\t{}\t{}\t{}'.format(i, m or '?', p or '?', s or '-'))
        return 0
    if sys.argv[1] == 'holders' and len(sys.argv) == 3:
        for pid, cmd in holders(int(sys.argv[2]), devs):
            print(pid, cmd)
        return 0
    if sys.argv[1] == 'pick' and len(sys.argv) == 5:
        # the Meteors' SDR: an index, or with use_device_string its serial number
        meteor = resolve(sys.argv[3] or '0', devs)
        if meteor is None:
            meteor = 0
        idx, mode = pick(sys.argv[2], meteor, sys.argv[4], devs)
        print('{} {}'.format('-' if idx is None else idx, mode))
        return 0
    if sys.argv[1] == 'meteor' and len(sys.argv) in (4, 5):
        # meteor WANT USE_DEVICE_STRING [DOWNLINK_SERIAL]: "<index> <serial> ok|fallback|none"
        idx, state = meteor_check(sys.argv[2], sys.argv[3] == 'true', sys.argv[4] if len(sys.argv) == 5 else '', devs)
        print('{} {} {}'.format('-' if idx is None else idx, (devs[idx][2] or '-') if idx is not None else '-', state))
        return 0
    if sys.argv[1] == 'serial' and len(sys.argv) == 3:
        # the serial number SatDump's --source_id needs for a setting ("1", "00000001", an index,
        # part of the model name); prints nothing when no connected RTL-SDR matches
        idx = resolve(sys.argv[2], devs)
        if idx is not None and devs[idx][2]:
            print(devs[idx][2])
        return 0
    if sys.argv[1] == 'geo' and len(sys.argv) == 7:
        meteor = resolve(sys.argv[3] or '0', devs)
        if meteor is None:
            meteor = 0
        idx, state = geo_pick(sys.argv[2], meteor, sys.argv[4],
                              sys.argv[5] if sys.argv[6] == 'true' else '', devs)
        if idx is None:
            print('- - none')
        else:
            print('{} {} {}'.format(idx, devs[idx][2] or '-', state))
        return 0
    if sys.argv[1] == 'hrpt' and len(sys.argv) == 7:
        meteor = resolve(sys.argv[3] or '0', devs)
        idx, state = hrpt_pick(sys.argv[2], 0 if meteor is None else meteor, *sys.argv[4:7], devs)
        print('{} {}'.format(state, (devs[idx][2] or '-') if idx is not None else '-'))
        return 0
    if sys.argv[1] == 'gain' and len(sys.argv) in (7, 8):
        g = gain_entry(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6],
                       sys.argv[7] if len(sys.argv) == 8 and sys.argv[7] != '-' else None, devs)
        if g is not None:
            print(int(g) if g == int(g) else g)
        return 0
    if sys.argv[1] == 'roles' and len(sys.argv) in (6, 7, 8):
        import json
        meteor = resolve(sys.argv[3] or '0', devs)
        if meteor is None:
            meteor = 0
        rx = sys.argv[4]
        other_want = sys.argv[2] if sys.argv[5] == 'true' else ''
        other = other_index(other_want, devs)
        out = []
        for i, (m, p, s) in enumerate(devs):
            role = 'spare'
            if rx == 'rtlsdr' and i == meteor:
                role = 'meteor+downlink' if i == other else 'meteor'
            elif i == other:
                role = 'downlink'
            if len(sys.argv) >= 7 and sys.argv[6] != '-':
                g, state = geo_pick(sys.argv[6] if sys.argv[6] != '*' else '', meteor, rx, other_want, devs)
                if g == i:
                    role = 'geo' if role == 'spare' else role + '+geo'
            if len(sys.argv) == 8 and sys.argv[7] != '-' and role == 'spare' and \
                    hrpt_pick(sys.argv[7], meteor, rx, other_want, sys.argv[6], devs)[0] == i:
                role = 'hrpt'
            out.append({'index': i, 'maker': m, 'model': p, 'serial': s, 'role': role})
        print(json.dumps(out))
        return 0
    if sys.argv[1] == 'claims' and len(sys.argv) == 3:
        # the dongles this project records with, from its sdr.json (roles above), for
        # Raspberry-Downlink on the same Pi (~/.ground-station, docs/two_projects.md)
        import json
        import time
        try:
            rows = json.load(open(sys.argv[2]))
        except (OSError, ValueError):
            rows = []
        out = []
        for r in rows:
            # the HRPT dish's dongle is never lent, like the other dish's: the other projects know it as that
            parts = [x for x in str(r.get('role', '')).replace('hrpt', 'geo').split('+') if x in ROLES]
            if parts and r.get('serial'):
                out.append({'role': '+'.join(parts), 'serial': r['serial'], 'index': r.get('index')})
        print(json.dumps({'project': 'satwx', 'made': int(time.time()), 'dongles': out}))
        return 0
    print(__doc__.strip().split('\n\n')[1], file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
