#!/usr/bin/env python3
"""Compact overview of the SFX library (references/sfx/library.json stays the source of truth).

  python3 .opencode/skills/sfx/scripts/library_summary.py                  # counts + one short line per sound
  python3 .opencode/skills/sfx/scripts/library_summary.py --ids            # just ids by category
  python3 .opencode/skills/sfx/scripts/library_summary.py --category outdoor --kind loop
  python3 .opencode/skills/sfx/scripts/library_summary.py --search bell    # id or prompt contains "bell"
  python3 .opencode/skills/sfx/scripts/library_summary.py --prompts        # full prompts
  python3 .opencode/skills/sfx/scripts/library_summary.py --problems       # only unrendered, weak or failed-gate takes

Read-only. Loops always want 3 takes of 10 s / 6 s / 15 s, one-shots 3 takes of 2 s (3 s for a few), so
the lengths aren't repeated per line; only takes that differ from that rule are flagged.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[4] / 'references' / 'sfx' / 'library.json'
DEFAULT_TAKES = 3


def load():
    if not LIBRARY.is_file():
        sys.exit(f'no library at {LIBRARY}')
    return json.loads(LIBRARY.read_text(encoding='utf-8'))


def state(sound):
    wanted = int(sound.get('takes', DEFAULT_TAKES))
    rendered = sound.get('rendered') or []
    weak = [i + 1 for i, r in enumerate(rendered) if not r.get('passed_gate', True)]
    parts = []
    if len(rendered) < wanted:
        parts.append(f'{len(rendered)}/{wanted} takes')
    elif wanted != DEFAULT_TAKES:
        parts.append(f'{wanted} takes')
    if weak:
        parts.append('weak ' + ','.join(map(str, weak)))
    return ', '.join(parts), bool(parts and (len(rendered) < wanted or weak))


def short(text, width):
    text = text.rstrip('.')
    return text if len(text) <= width else text[: width - 1].rstrip() + '…'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--category')
    ap.add_argument('--kind', choices=['loop', 'oneshot'])
    ap.add_argument('--search', help='keep sounds whose id or prompt contains this text')
    ap.add_argument('--ids', action='store_true', help='only ids, grouped by category')
    ap.add_argument('--prompts', action='store_true', help='show full prompts')
    ap.add_argument('--problems', action='store_true', help='only sounds not fully rendered or with weak takes')
    ap.add_argument('--width', type=int, default=70, help='prompt width in the default view')
    args = ap.parse_args()

    library = load()
    sounds = library['sounds']
    shown = []
    for s in sounds:
        if args.category and s['category'] != args.category:
            continue
        if args.kind and s['kind'] != args.kind:
            continue
        if args.search and args.search.lower() not in (s['id'] + ' ' + s['prompt']).lower():
            continue
        st, bad = state(s)
        if args.problems and not bad:
            continue
        shown.append((s, st))

    cats = Counter(s['category'] for s in sounds)
    kinds = Counter(s['kind'] for s in sounds)
    print(f'{len(sounds)} sounds ({kinds["loop"]} loops, {kinds["oneshot"]} one-shots): '
          + ', '.join(f'{c} {n}' for c, n in sorted(cats.items())))
    print('loops: 3 takes of 10/6/15 s; one-shots: 3 takes of 2 s (3 s for a few). Only exceptions are flagged.')
    if len(shown) != len(sounds):
        print(f'showing {len(shown)} of {len(sounds)}')
    last = None
    for s, st in shown:
        if s['category'] != last:
            last = s['category']
            print(f'\n[{last}]')
        if args.ids:
            print(f'  {s["id"]}' + (' (loop)' if s['kind'] == 'loop' else ''))
            continue
        extra = f'  <{st}>' if st else ''
        secs = '' if (s['kind'] == 'loop' and s['seconds'] == 10) or (s['kind'] == 'oneshot' and s['seconds'] == 2) else f' {s["seconds"]}s'
        prompt = s['prompt'] if args.prompts else short(s['prompt'], args.width)
        print(f'  {s["id"]:<28} {"loop" if s["kind"] == "loop" else "shot"}{secs}{extra}  {prompt}')


if __name__ == '__main__':
    main()
