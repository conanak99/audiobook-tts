#!/usr/bin/env python3
"""Check (and optionally fill in) the sounds in a book's sex scenes, from enhance.txt.

  python3 .opencode/skills/audiobook/scripts/heat_sounds.py <script.txt>            # report only
  python3 .opencode/skills/audiobook/scripts/heat_sounds.py <script.txt> --apply    # add sounds, then run `audiobook check`

A "heat line" is a woman's line whose enhance.txt direction is a heat one (breathless, begging, pleading,
whimpering, crying out, sobbing, tearful, dazed, overwhelmed, gasping, desperate, trembling, helpless ...).
Directions alone leave a sex scene dry, so about two thirds of the heat lines should carry one sound
(`[soft moan]`, `[moans]`, `[whimpers]`, `[gasps]`, `[pants]`), picked from the narration right after the line
(`rên` -> moans, `nức nở` -> whimpers, `thở hổn hển` -> gasps), else from the direction. The report exits 1 when
fewer than 30% of the heat lines have a sound.

--apply keeps the words, adds at most one sound per line (after the first comma or ellipsis, else before or after
the words), skips 30% of the heat lines on purpose (a string of sounds sounds fake and hits the frame cap),
leaves lines that already have a bracket sound alone (so it can run twice) and saves the old file once as
enhance.before-sounds.txt. Men and the narrator get nothing.
"""
import re
import shutil
import sys
import zlib
from collections import defaultdict
from pathlib import Path

HEAT = {'breathless', 'begging', 'crying out', 'sobbing', 'overwhelmed', 'dazed', 'whimpering', 'pleading', 'gasping',
        'tearful', 'desperate', 'trembling', 'strained', 'helpless', 'defiant'}
SOUND = re.compile(r'\[(?:soft moan|moans?|whimpers?|gasps?|pants?|sobs?|groans?|sighs?|wet kiss|slurps?)\]')
MIN_SHARE = 0.3
SKIP_PERCENT = 30


def pick(words, narr):
    n = narr.lower()
    if re.search(r'rên|ưm|rền rĩ', n):
        return 'moans' if re.search(r'gào|hét|khóc|rỉ', n) else 'soft moan'
    if re.search(r'nức nở|thút thít|khóc|nghẹn|van nài|sụt sịt|thì thầm van', n):
        return 'whimpers'
    if re.search(r'thở hổn hển|thở gấp|thở hắt|thở dốc|hít gấp|hổn hển|hét|kêu lên|gào', n):
        return 'gasps'
    if words & {'crying out', 'gasping', 'overwhelmed'}:
        return 'gasps'
    if words & {'sobbing', 'tearful', 'whimpering', 'begging', 'pleading', 'desperate'}:
        return 'whimpers'
    if words & {'dazed', 'breathless'}:
        return 'pants'
    return 'soft moan'


def heat_lines(script, enhance):
    lines = script.read_text(encoding='utf-8').split('\n')
    women = {m.group(1) for l in lines if (m := re.match(r'@speaker (.+?) female\??$', l))}
    by = defaultdict(list)
    for i, l in enumerate(lines):
        m = re.match(r'\[([^\]]+)\] (.*)$', l)
        if m and m.group(1) in women:
            by[m.group(2).strip()].append(i + 1)
    used, out = set(), []
    for e in enhance.read_text(encoding='utf-8').split('\n'):
        m = re.match(r'L(\d+): \[([^\]]+)\] (.*)$', e)
        if not m:
            out.append((e, None))
            continue
        ln0, dirs, text = int(m.group(1)), m.group(2), m.group(3)
        key = re.sub(r'\s*\[[^\]]*\]\s*', ' ', text).strip()
        cand = by.get(key) or by.get(re.sub(r'\s*<[^>]*>\s*', '', key).strip())
        if not cand:
            out.append((e, None))
            continue
        free = [c for c in cand if c not in used] or cand
        ln = min(free, key=lambda x: abs(x - ln0))
        used.add(ln)
        words = {w.strip() for w in dirs.split(',')}
        nxt = lines[ln] if ln < len(lines) else ''
        narr = nxt[11:] if nxt.startswith('[narrator]') and len(nxt) < 160 else ''
        out.append((e, dict(ln0=ln0, ln=ln, dirs=dirs, text=text, words=words, narr=narr, heat=bool(words & HEAT))))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    script = Path(args[0])
    enhance = script.with_name('enhance.txt')
    if not enhance.is_file():
        sys.exit(f'no {enhance}')
    entries = heat_lines(script, enhance)
    heat = [i for _, i in entries if i and i['heat']]
    have = [i for i in heat if SOUND.search(i['text'])]
    share = len(have) / len(heat) if heat else 1.0
    print(f'{len(heat)} heat lines, {len(have)} with a sound ({share:.0%}); minimum {MIN_SHARE:.0%}')
    if '--apply' not in sys.argv:
        for i in [i for i in heat if not SOUND.search(i['text'])][:5]:
            print(f'  L{i["ln0"]}: [{i["dirs"]}] {i["text"][:70]}')
        sys.exit(0 if share >= MIN_SHARE else 1)
    backup = enhance.with_name('enhance.before-sounds.txt')
    if not backup.exists():
        shutil.copy(enhance, backup)
    out, added = [], 0
    for e, i in entries:
        if i and i['heat'] and not SOUND.search(i['text']) and '[' not in i['text'] \
                and zlib.crc32(str(i['ln']).encode()) % 100 >= SKIP_PERCENT:
            snd = pick(i['words'], i['narr'])
            text = i['text']
            mm = re.search(r'^(.{6,}?[,…!?.]+)\s+(\S.*)$', text)
            if mm and len(mm.group(2)) > 3:
                text = f'{mm.group(1)} [{snd}] {mm.group(2)}'
            elif re.search(r'(\.\.\.|…|!)$', text):
                text = f'{text} [{snd}]'
            else:
                text = f'[{snd}] {text}'
            e = f'L{i["ln0"]}: [{i["dirs"]}] {text}'
            added += 1
        if e or e == '':
            out.append(e)
    enhance.write_text('\n'.join(x for x in out if x) + '\n', encoding='utf-8')
    print(f'added {added} sounds; now run: python3 -m viettts audiobook check {script}')


if __name__ == '__main__':
    main()
