#!/usr/bin/env python3
"""What a scheduled Meteor pass will record, for the web panel (Passes page and Satellites tab).

    pass_plan.py NAME EPOCH SDR_INDEX

NAME is the satellite as scheduled ("METEOR-M2 3", "METEOR-M2 4"), EPOCH the pass's start
(Unix seconds), SDR_INDEX the RTL-SDR it records on ("-" when unknown or not an RTL-SDR).
schedule_captures.sh calls this for every pass it schedules; the JSON line printed goes into
predict_passes.plan.

Settings come from ~/.raspberry-satwx.conf (the same file the receive scripts read):

    {"down": [{"kind", "mhz", "mode", "dec", "use": "main"}],
     "sdr": {"type", "index"?, "maker"?, "model"?, "serial"?, "addr"?},
     "gain", "bias", "rec": "satdump", "rate" (MS/s), "doppler" (kHz)}

It never fails a schedule: on any error it prints {} and the page shows the pass without it.
"""
import json
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

C_KMS = 299792.458
RANGE_RATE_KMS = 7.0       # a low orbit's range rate near the horizon: the largest Doppler shift


def conf():
    out = {}
    path = os.environ.get('SW1_CONF') or os.path.expanduser('~/.raspberry-satwx.conf')
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, v = line.split('=', 1)
                try:
                    parts = shlex.split(v, comments=True)
                except ValueError:
                    parts = [v]
                out[k.strip()] = parts[0] if parts else ''
    except OSError:
        pass
    return out


def num(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def sdr_info(c, index):
    rx = c.get('RECEIVER_TYPE', 'rtlsdr') or 'rtlsdr'
    if rx == 'rtltcp':
        return {'type': 'rtltcp', 'addr': c.get('RTLTCP_ADDRESS', '')}
    if rx != 'rtlsdr':
        return {'type': rx}
    out = {'type': 'rtlsdr'}
    if index in (None, '', '-'):
        return out
    try:
        import rtlsdr_list
        devs = rtlsdr_list.devices()
        i = int(index)
        out['index'] = i
        if 0 <= i < len(devs):
            out['maker'], out['model'], out['serial'] = devs[i]
    except Exception:
        pass
    return out


def sdr_gain(c, which):
    """Like common.sh's sdr_gain: the sdr_gains entry for a receiver (an index, or meteor /
    geo), or None (v2.23.0)."""
    if not c.get('SDR_GAINS'):
        return None
    try:
        import rtlsdr_list
        meteor = c.get('METEOR_M2_3_SDR_DEVICE_ID', '0') if c.get('USE_DEVICE_STRING') == 'true' else '0'
        geo = c.get('GEO_SDR_DEVICE', '') if c.get('GEO_SAT') and c.get('GEO_RECEIVER', 'rtlsdr') == 'rtlsdr' else None
        g = rtlsdr_list.gain_entry(c.get('SDR_GAINS'), str(which), meteor or '0', c.get('RECEIVER_TYPE', 'rtlsdr') or 'rtlsdr',
                                   '', geo, rtlsdr_list.devices())
    except Exception:
        return None
    return None if g is None else (int(g) if g == int(g) else g)


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip().split('\n\n')[1], file=sys.stderr)
        return 2
    name = argv[1]
    int(argv[2])                     # the pass's start: checked, kept for the old call form
    index = argv[3] if len(argv) > 3 else '-'
    c = conf()
    down, out = [], {}

    if not name.startswith('METEOR'):
        print('{}')
        return 0
    n = 'M2_4' if name.endswith('4') else 'M2_3'
    k80 = c.get('METEOR_%s_80K_INTERLEAVING' % n) == 'true'
    mhz = num(os.environ.get('METEOR_%s_FREQ' % n) or c.get('METEOR_%s_FREQ' % n), 137.9)   # common.sh
    down.append({'kind': 'lrpt', 'mhz': mhz, 'use': 'main', 'dec': 'SatDump',
                 'mode': 'LRPT ' + ('80k' if k80 else '72k') + ' OQPSK'})
    rx = c.get('RECEIVER_TYPE', 'rtlsdr') or 'rtlsdr'
    sg = sdr_gain(c, 'meteor')
    out.update({'gain': sg if sg is not None else c.get('METEOR_%s_GAIN' % n, ''), 'bias': bool(c.get('METEOR_%s_ENABLE_BIAS_TEE' % n)),
                'rec': 'satdump', 'rate': 2.0 if rx in ('hackrf', 'sdrplay', 'mirisdr') else 1.024})
    out['sdr'] = sdr_info(c, index)

    out['down'] = down
    main_mhz = next((d['mhz'] for d in down if d['use'] == 'main'), None)
    if main_mhz:
        out['doppler'] = round(main_mhz * RANGE_RATE_KMS / C_KMS * 1000, 1)
    print(json.dumps(out, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except Exception as exc:          # never fail a schedule over the page's details
        print('pass_plan.py: %s' % exc, file=sys.stderr)
        print('{}')
        sys.exit(0)
