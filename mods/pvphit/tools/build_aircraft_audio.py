"""Synthesize original weapon sounds for the Draft Skimmer and Anvil Gunship.

Python standard library only (same approach as tools/build_presentation.py, which is not
used or changed). Deterministic: a fixed seed per sound, so rebuilding is byte-identical.

  audio/aircraft/skimmer-fire.wav  single rotary-gun report with rattle (the engine plays it per
                                   shot, so the 2-shot burst sounds as two reports)
  audio/aircraft/anvil-fire.wav    induction charge whine rising into a heavy crack and rumble
  audio/aircraft/manifest.json     provenance and sha256 of each file

--check rebuilds in memory and fails if a written file differs.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import math
import random
import wave

MOD = Path(__file__).resolve().parents[1]
OUT = MOD / 'audio/aircraft'
RATE = 22050   # matches audio/induction.wav and audio/scout.wav


def skimmer(rng):
    duration, low, out = .20, 0.0, []
    for i in range(round(duration * RATE)):
        t = i / RATE
        n = rng.uniform(-1, 1)
        low += .06 * (n - low)
        v = 0.0
        for start in (0,):                       # one report; Report plays once per burst shot
            q = t - start
            if q >= 0:
                v += (.30 * math.sin(2 * math.pi * 165 * q) * math.exp(-q * 28)
                      + .30 * n * math.exp(-q * 70) + .25 * low * math.exp(-q * 18))
        if (i // 140) % 2 == 0:                  # rotary rattle
            v += .05 * n * math.exp(-t * 9)
        out.append(v * min(1, t / .002, (duration - t) / .02))
    return out


def anvil(rng):
    duration, low, out = .95, 0.0, []
    charge = .22
    for i in range(round(duration * RATE)):
        t = i / RATE
        n = rng.uniform(-1, 1)
        low += .035 * (n - low)
        if t < charge:                           # rising induction whine
            f = 420 + 1400 * (t / charge) ** 2
            v = .13 * (t / charge) * (math.sin(2 * math.pi * f * t) + .3 * math.sin(4 * math.pi * f * t))
        else:
            q = t - charge
            v = (.34 * n * math.exp(-q * 45)                         # crack
                 + .32 * math.sin(2 * math.pi * 58 * q) * math.exp(-q * 5.5)  # body thump
                 + .32 * low * math.exp(-q * 4.5)                  # rumble tail
                 + .06 * math.sin(2 * math.pi * 1820 * q) * math.exp(-q * 30))  # coil ring-off
        out.append(v * min(1, t / .004, (duration - t) / .04))
    return out


SOUNDS = {'skimmer-fire': (skimmer, 'rotary-gun report for FCSkimmerGun (played per shot)'),
          'anvil-fire': (anvil, 'induction charge and crack for FCAnvilDriver')}


def render(name):
    fn, _ = SOUNDS[name]
    seed = int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], 'little')
    samples = fn(random.Random(seed))
    mean = sum(samples) / len(samples)
    samples = [s - mean for s in samples]
    peak = max(map(abs, samples))
    if peak >= .9:
        raise ValueError(f'{name}: clipping risk (peak {peak:.2f})')
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b''.join(int(max(-1, min(1, s)) * 32767).to_bytes(2, 'little', signed=True) for s in samples))
    return buffer.getvalue(), peak, len(samples) / RATE


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    files = {}
    for name, (_, description) in SOUNDS.items():
        data, peak, seconds = render(name)
        path = OUT / f'{name}.wav'
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f'{path} differs from a fresh build')
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        files[path.name] = {'sha256': hashlib.sha256(data).hexdigest(), 'seconds': round(seconds, 3),
                            'peak': round(peak, 3), 'description': description}
    manifest = {'generator': 'tools/build_aircraft_audio.py',
                'generator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'format': f'mono 16-bit {RATE} Hz WAV',
                'provenance': 'Original deterministic synthesis; no external samples.',
                'status': 'awaiting owner listening acceptance', 'files': files}
    if args.check:
        print('Rebuilt in memory: identical.')
    else:
        (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps(files, indent=2))


if __name__ == '__main__':
    main()
