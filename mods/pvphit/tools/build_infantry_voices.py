"""Original synthesized voice sets for the Kiln Wardens (owner, 2026-12-03: "do voices for now").

  python3 tools/build_infantry_voices.py --output audio/infantry      (the directory must not exist)

Same approach as tools/build_presentation.py (Python stdlib synthesis, no speech, no recordings), but a
different timbre so infantry is not mistaken for vehicles: command chirps pass through a "helmet grille"
(odd harmonics, a fast ring modulation and a breath of band noise) instead of the vehicles' clean sine
chirps. Pitch separates the units: Breacher lower, Engineer higher.

Writes <output>/*.wav, <output>/manifest.json, art/army-expansion-infantry-animation/warden/voices-preview.wav
(every clip in order, for listening; kept out of audio/ so it does not ship), and <output>/../infantry-voices.yaml (voice sets FurnaceTrooper, FurnaceBreacher,
FurnaceEngineer; registered in mod.yaml since the owner accepted the infantry, 2026-12-03).
--yaml-only rewrites just the voice YAML after checking the clips against the manifest.
Loudness matches the existing clips: commands peak at -16.2 dBFS, deaths at -6.6 dBFS.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import random
import struct
import wave

MOD = Path(__file__).resolve().parents[1]
RATE = 44100
PITCH = {'trooper': 1.0, 'breacher': .80, 'engineer': 1.20}
CHIRPS = {'select-1': [(0, 620), (.085, 820)], 'select-2': [(0, 820), (.07, 620), (.14, 820)],
          'move': [(0, 560), (.075, 900)], 'attack': [(0, 960), (.06, 960), (.12, 680)],
          'action': [(0, 600), (.08, 760), (.16, 980)]}
KINDS = {'trooper': ('select-1', 'select-2', 'move', 'attack'),
         'breacher': ('select-1', 'select-2', 'move', 'attack'),
         'engineer': ('select-1', 'select-2', 'move', 'action')}
DEATHS = ('die-1', 'die-2', 'die-3', 'burned', 'zapped')
PREVIEW = MOD/'art/army-expansion-infantry-animation/warden/voices-preview.wav'
PEAK = {'command': 10**(-16.2/20), 'death': 10**(-6.6/20)}


def rng_for(name):
    return random.Random(int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], 'little'))


def command(name, unit, kind):
    rng, pitch = rng_for(name), PITCH[unit]
    tones = CHIRPS[kind]
    duration = max(t for t, _ in tones) + .17
    out, low = [], 0.
    for i in range(round(duration*RATE)):
        t = i/RATE
        n = rng.uniform(-1, 1)
        low += .3*(n-low)
        v = 0.
        for start, f in tones:
            q = t-start
            if 0 <= q < .12:
                env = min(1, q/.005, (.12-q)/.015)*math.exp(-q*24)
                w = 2*math.pi*f*pitch*q
                grille = math.sin(w) + .33*math.sin(3*w) + .2*math.sin(5*w) + .12*math.sin(7*w)
                ring = .75 + .25*math.sin(2*math.pi*(41*pitch)*q)
                v += env*grille*ring + env*.18*low
        # open/close squelch clicks of the helmet radio
        if t < .004 or duration-.03 < t < duration-.026:
            v += .5*n
        out.append(v)
    return out


def clank(t, rng_phase, scale=1.):
    """Armour plate hitting the ground: inharmonic partials, fast decay."""
    return scale*sum(a*math.sin(2*math.pi*f*t+p)*math.exp(-t*d)
                     for (f, a, d), p in zip(((310, .5, 16), (847, .35, 22), (1390, .25, 30), (2210, .15, 40)), rng_phase))


def death(name, kind):
    rng = rng_for(name)
    variant = {'die-1': 0, 'die-2': 1, 'die-3': 2}.get(kind, 0)
    duration = {'burned': 1.3, 'zapped': 1.1}.get(kind, 1.0)
    phase = [rng.uniform(0, 6.3) for _ in range(4)]
    hit = (.34, .42, .30)[variant] if kind.startswith('die') else (.95 if kind == 'burned' else .78)
    out, low, crackle = [], 0., 0.
    for i in range(round(duration*RATE)):
        t = i/RATE
        n = rng.uniform(-1, 1)
        low += .06*(n-low)
        v = 0.
        if kind.startswith('die'):
            # the helmet radio's last chirp falls and is cut by a static burst
            f0 = (720, 640, 800)[variant]
            if t < .26:
                f = f0*(1-.6*t/.26)
                w = 2*math.pi*f*t
                v += .45*(math.sin(w)+.3*math.sin(3*w))*min(1, t/.005)*(1-t/.26)
            if .2 <= t < .34:
                v += .55*n*math.exp(-(t-.2)*18)
            v += .5*low*math.exp(-t*5)
        elif kind == 'burned':
            # roaring hiss with crackle, the radio tone sagging under it
            crackle = 1. if rng.random() < .0016 else crackle*.86
            v += (.35*low + .22*n)*min(1, t/.05)*math.exp(-t*1.6) + .6*crackle*n
            if t < .6:
                v += .25*math.sin(2*math.pi*(520-300*t)*t)*(1-t/.6)
        else:
            # coil discharge: a buzzing arc that stutters, then a last snap
            buzz = ((t*95) % 1)*2-1 + .5*(((t*190) % 1)*2-1)
            gate = 1. if math.sin(2*math.pi*13*t + 3*math.sin(2*math.pi*3*t)) > -.2 else .15
            v += .32*buzz*gate*math.exp(-t*2.2) + .25*n*gate*math.exp(-t*3)
            if abs(t-.62) < .02:
                v += .8*n
        if t >= hit:
            v += clank(t-hit, phase, .9)
        out.append(v*max(0, min(1, t/.002, (duration-t)/.03)))
    return out


def normalise(samples, peak):
    mean = sum(samples)/len(samples)
    samples = [s-mean for s in samples]
    top = max(map(abs, samples))
    return [s*peak/top for s in samples]


def write(path, samples):
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        stream.writeframes(struct.pack('<'+'h'*len(samples), *(round(s*32767) for s in samples)))


def clips_and_preview(stage):
    clips, preview = [], []
    gap = [0.]*round(.35*RATE)
    for unit, kinds in KINDS.items():
        for kind in kinds:
            name = f'{unit}-{kind}'
            clips.append((name, 'command', unit, kind, normalise(command(name, unit, kind), PEAK['command'])))
    for kind in DEATHS:
        name = f'warden-{kind}'
        clips.append((name, 'death', 'all', kind, normalise(death(name, kind), PEAK['death'])))
    entries = []
    for name, category, unit, kind, samples in clips:
        path = stage/f'{name}.wav'
        write(path, samples)
        preview += samples+gap
        entries.append(dict(name=name, category=category, unit=unit, kind=kind, seconds=round(len(samples)/RATE, 3),
                            peak_dbfs=round(20*math.log10(max(map(abs, samples))), 2),
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    write(PREVIEW, preview)   # review only: audio/ ships whole, art/ ships only referenced PNGs
    return entries, preview


def voice_yaml(out):
    voices = ['# Generated by tools/build_infantry_voices.py: original synthesized tones, no speech.',
              '# Die/Burned/Zapped are played by ^Infantry DeathSounds (Burned = FireDeath, Zapped = ElectricityDeath).']
    prefix = 'pvphit|' + str(out.relative_to(MOD)) + '/'
    deaths = ['\t\tDie: warden-die-1, warden-die-2, warden-die-3', '\t\tBurned: warden-burned', '\t\tZapped: warden-zapped']
    for unit, kinds in KINDS.items():
        voices += [f'Furnace{unit.title()}:', '\tDefaultVariant: .wav', f'\tDefaultPrefix: {prefix}', '\tVoices:',
                   f'\t\tSelect: {unit}-select-1, {unit}-select-2', f'\t\tMove: {unit}-move']
        # Action is the engine's default order voice (Guard, Passenger, ...): fighters reuse their move clip.
        voices += [f'\t\tAttack: {unit}-attack', f'\t\tAction: {unit}-move'] if 'attack' in kinds else [f'\t\tAction: {unit}-action']
        voices += deaths
    return voices


def build(out):
    if out.exists():
        raise SystemExit(f'{out} exists; use a new directory')
    stage = out.with_name('.'+out.name+'.partial')
    stage.mkdir(parents=True)
    entries, preview = clips_and_preview(stage)
    (stage/'infantry-voices.yaml').write_text('\n'.join(voice_yaml(out))+'\n')
    receipt = {'source': 'tools/build_infantry_voices.py', 'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'provenance': 'Original Python standard-library synthesis; no speech, recordings or external samples.',
               'status': 'accepted with the infantry values (owner, 2026-12-03); registered in mod.yaml Voices',
               'preview': str(PREVIEW.relative_to(MOD))+' plays every clip in the order listed, 0.35 s apart',
               'clips': entries}
    (stage/'manifest.json').write_text(json.dumps(receipt, indent=2)+'\n')
    os.replace(stage/'infantry-voices.yaml', out.parent/'infantry-voices.yaml')
    os.rename(stage, out)
    print(f'Built {len(entries)} clips in {out}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', type=Path, default=MOD/'audio/infantry')
    parser.add_argument('--yaml-only', action='store_true',
                        help='rewrite only ../infantry-voices.yaml for an existing, unchanged clip directory')
    a = parser.parse_args()
    if a.yaml_only:
        out = a.output.resolve()
        manifest = json.loads((out/'manifest.json').read_text())
        for e in manifest['clips']:
            if hashlib.sha256((out/(e['name']+'.wav')).read_bytes()).hexdigest() != e['sha256']:
                raise SystemExit('clip changed since build: '+e['name'])
        (out.parent/'infantry-voices.yaml').write_text('\n'.join(voice_yaml(out))+'\n')
        raise SystemExit(0)
    build(a.output.resolve() if a.output.is_absolute() else (Path.cwd()/a.output).resolve())
