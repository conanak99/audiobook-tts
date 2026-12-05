---
name: Vietnamese audiobook builder
description: Use when the user asks to make a Vietnamese audiobook / M4B / BookPlayer file from story_vn.md, review or fix who speaks which line, pick narrator/male/female voices (VieNeu or Drama-3), direct Drama-3 performances with enhance.txt tags, or check and verify an audiobook build.
---

# Vietnamese audiobook builder

Run every command from the vietTTS repository root (the directory containing `viettts/` and `engines/`), using the system `python3`. The entry point is `python3 -m viettts audiobook`. Pass stories by **absolute path**; images next to the story are used for the cover. Work products go to `outputs/audiobooks/<title-slug>/`.

Typical request: the user gives a story (`story_vn.md`) and a **female voice**: either an onboarded voice (see `references/voices.md`) or a new video/audio file. Drama-3 works only with **onboarded** voices, so onboard a new file first with the **voice-onboarding** skill. Everything else has a default; don't ask about engines or male voices unless the user brings them up.

A script with no narrator and no quotes, where one or two women speak every line to the listener (a voice drama, ASMR or audio roleplay), goes to the **voice-drama** skill instead: it skips parse and the speaker review.

Pipeline: **parse → you review speakers → check → voices (you write `cast.json`) → you enhance the Drama-3 lines → pilot: build chapter 1 → the user listens and approves → full volume (background) → verify.** The rules attribute ~93% of quotes; you, the agent, are the reviewer for the rest, and the director of the heroine's performance. Never hand either job to a local LLM: a 4B model scored 54% (chance) on speakers.

## 1. Parse

```sh
python3 -m viettts audiobook parse /abs/path/story_vn.md
```

It prints the script path, chapter/quote counts, speakers with genders, and the number of open review items. An existing `script.txt` is never overwritten without `--force`, which would discard earlier review work, so ask the user before using it. Options: `--narrator ta|tôi` if detection is wrong, `--narrator-gender female` for a female first-person narrator, `--no-cover`.

## 2. Review speakers (your job)

Loop until no items are open:

```sh
python3 -m viettts audiobook review <script.txt> --batch 100
```

Each batch shows numbered context windows.
- Lines to decide start with `>>> L<n> [guess?]`.
- `[?]` means unknown.
- `SPEAKER X (guess: …)` items ask you to confirm a gender. Genders learned from context are only guesses, so confirm each against the example lines. If the examples don't fit that person (for example, the heroine's words credited to her absent husband), the lines were credited to the wrong person; fix them as well.

Decide each item from context; read `references/attribution.md` once for the Vietnamese conventions. **Context lines can be wrong too**, so correct any you notice by line number. Then write a compact answers file and apply it:

```text
SPEAKER Mei: female
RELABEL female: new: Zinie | female   # the generic "female" id is really Zinie (open "?" marks are kept)
L32: Zinie
L40: tôi
L157: Zinie                 # a context line that was wrong
L901: narrator              # not spoken dialogue (a sign, a thought, a sound)
L955: new: Lão Cố | male    # a person not yet listed
```

```sh
python3 -m viettts audiobook apply-review <script.txt> answers.txt
```

- Answer every `>>>` item in the batch, including the guesses you agree with; that clears their `?`. The command prints how many items are still open.
- Use only ids from the speaker list, `narrator`, `new: Name | gender`, or a name declared by `RELABEL … new:` in the same file. `apply-review` rejects unknown ids and line numbers that don't point at a `[speaker] text` line. It backs up the script on every run.
- `RELABEL` is applied before the `L` answers, and it only renames speakers; it doesn't change voices. Use it when a generic `male`/`female` id is clearly one named person, so that cast overrides can target that name.
- For a long book (often 50–300 items), keep the batch size at 40 or less and process the batches one after another; `review` always shows the next open items.
- If you are unsure about a line, keep the guess and tell the user its line number rather than inventing a speaker.

## 3. Check

```sh
python3 -m viettts audiobook check <script.txt>
```

This flags confident lines that look suspicious: a female speaker using `nàng` or `nương tử`, a male speaker using `chàng` or `thiếp`, long quoted passages left in narration, and speakers with only one or two lines. Many findings are false positives, for example a woman describing another woman as `nàng`. Read each flagged line in `script.txt` with its neighbours. Fix real errors with the same `L<n>: speaker` answers file; `apply-review` works on any dialogue line. Exit code 1 means the script is not buildable yet: `[?]` lines or speakers of unknown gender remain.

You may also edit `script.txt` directly. Keep the `[speaker] text` format and never change the text itself. Performance tags go in `enhance.txt` (step 5), never in `script.txt`.

## 4. Voices

All voices go in **one cast file**: write `<audiobook dir>/cast.json` next to `script.txt` and build with `--cast <audiobook dir>/cast.json`. There are no separate voice flags. The book keeps its own choices, so reruns and pilots use the same voices. Start from `casts/mixed.json` (the defaults): narration and the other men run on fast VieNeu, and the heroine and the MC's dialogue are cloned with Drama-3. The cast has no engine setting: each voice picks its own. A **VieNeu voice name** runs on VieNeu, and an **onboarded voice id** (`lynasa`) runs on Drama-3; the builder resamples and levels so the two blend. Raw audio files are refused: every Drama-3 voice must be onboarded, meaning it has a clean cut, a reviewed transcript and auditioned samples. That is what keeps retries and odd pauses low.

```json
{"voices": {"narrator": "Thiện Minh", "mc": "thien-minh-drama", "male": "Hải Đăng", "female": "lynasa"}}
```

| Key in `voices` | Default | Notes |
|---|---|---|
| `narrator` | VieNeu **Thiện Minh** | The narration. **Hải Đăng** is the alternative if the user asks. |
| `male` | VieNeu **Hải Đăng** | Other men only. Use Thiện Minh if Hải Đăng is the narrator. |
| `female` | the user's choice | See below. |
| `mc` | **`thien-minh-drama`** while `narrator` is Thiện Minh, else the narrator voice | The first-person MC's dialogue (`ta`/`tôi`). `thien-minh-drama` is the Drama-3 clone of Thiện Minh: the same person as the narration, but it takes `enhance.txt` tags. With another narrator, set `mc` yourself (e.g. `hai-dang-drama` for Hải Đăng); a female first-person narrator needs a female `mc` or none. |
| `<speaker id>` | not set | A speaker from `script.txt` with their own voice, e.g. a second woman `"Bạch Thanh Thanh": "nika-linh-lan"`. |

The female voice:
- **An onboarded voice** (the user names it, e.g. "Lynasa"): use its id from the table in `references/voices.md`, e.g. `"female": "lynasa"`. Check that its status is onboarded with `python3 -m viettts voice list`.
- **A new file or link** (video, audio, YouTube, stream): run the **voice-onboarding** skill first. That means cutting a clean clip, transcribing and reviewing it, auditioning samples with the user, and approving. Then use the new id. Never put a raw file in the cast; the build refuses it.
- **Nothing given:** suggest 2–3 onboarded voices whose `fits`/`style` suit the heroine, give the user their `samples/` paths to listen to, and let them pick. If they don't care, use the default (`shirone-mika`).

Only when the user asks for it, put everyone on one engine by choosing only that engine's voices:
- All VieNeu: VieNeu names only, Ngọc Huyền for women and `"mc": "Thiện Minh"` (`casts/vieneu.json`). Fastest: with the default 4 parallel workers (`--workers`) on the default GGUF backend. If `build.log` says `GGUF unavailable`, the build still works on ONNX; run `brew install audio-cpp` (from the `0xShug0/audio-cpp` tap) for the speedup.
- All Drama-3: onboarded ids only (e.g. `thien-minh-drama`, `hai-dang-drama`, `adam-bua-drama` for the men, cloned from the VieNeu voices) or the `make-ref` references (`casts/drama3.json`).

### Write the cast file

Do this after step 3, once every speaker has a gender, and before the pilot.

1. **Reuse first.** If `<audiobook dir>/cast.json` already exists (a rebuild), keep it and change only what the user asks for. For the next volume of a series, copy the previous volume's `cast.json`, so the heroine and narrator keep their voices across volumes. Then redo steps 2–4 below: speaker ids can differ between volumes.
2. **List the speakers and their lines** in `script.txt`. Ids, genders and the MC (marked `narrator`) are on the `@speaker` lines:
   ```sh
   grep '^@speaker' <script.txt>
   grep -o '^\[[^]]*\]' <script.txt> | sort | uniq -c | sort -rn
   ```
   Example: `@speaker ta male narrator` (the MC), `@speaker Khả Khả female`, and counts like `404 [narrator]`, `291 [Khả Khả]`, `91 [ta]`.
3. **Decide who gets which voice.**
   - Start from the four roles in the table above. With one heroine, `female` already covers every woman, so no speaker keys are needed.
   - When two women with many lines share scenes, they sound like one person under `female`. Suggest a second onboarded voice for the second woman, and add her speaker key only after the user agrees. The same goes for a major male character, with a VieNeu male voice.
   - **Known characters first:** look every speaker up in `references/characters.md` (main characters only, one voice each across all books of a universe) and use the voice listed there. Match by the character, not just the id: the parser may name her differently, so `RELABEL` to the id in the table during step 2. A listed character keeps her voice even if that breaks the three-voice rule below.
   - **At most three female voices per book**, for characters not yet in `characters.md`: one for the heroine (`female`) and at most two more for the supporting women. With more supporting women than that, give each one of those two voices: the women with the most lines (or who share scenes) get different voices, and minor women reuse one of them. Never add a fourth female voice for an unlisted character, even a one-line one. Prefer voices the book already uses through `characters.md`.
   - **After the build**, add new main characters (recurring across books, or carrying a large part of this one) and their voices to `characters.md`; leave side and minor characters out. Update an entry whenever the user changes that character's voice.
   - `mc` follows the table: leave it out (the default `thien-minh-drama`) unless the narrator isn't Thiện Minh or the user asks for another MC voice.
4. **Write the file** with the exact ids from `@speaker`, including diacritics and capitals: `"Sương Nguyệt"`, not `"Suong Nguyet"`. A key that isn't a role or a speaker is ignored. If a generic `male`/`female` id is really one named person, `RELABEL` it in step 2 first, so the cast can name them.
   ```json
   {
     "voices": {
       "narrator": "Thiện Minh",
       "mc": "thien-minh-drama",
       "male": "Hải Đăng",
       "female": "lynasa",
       "Bạch Thanh Thanh": "nika-linh-lan"
     }
   }
   ```
   - Voices are VieNeu names from `references/voices.md` (only the names in `VIENEU_VOICES`) or onboarded ids (`python3 -m viettts voice list`).
   - Leave out the keys you don't change, or spell out the defaults so the file documents the book. Both build the same. Roles left out get the `casts/mixed.json` voices.
   - Never add an `"engine"` key: the build refuses it. The voices decide the engine.
5. **Check it.** The build checks the cast before it synthesizes anything. An unknown voice (or a leftover `"engine"` key) stops it with a message naming the bad value. Then read the start of `build.log`:
   - `[1/4] Planning script.txt (mixed, cast cast.json); MC "ta" uses the mc voice: narrator=…, male=…, female=…` lists every voice and which one the MC uses.
   - `warning: cast key "…" is not a role … or a speaker` means a typo or an id from another volume. The build doesn't stop: that speaker is read with the default voice. Stop it, fix the key and rerun. Only that speaker's lines are made again.

Changing a voice later re-synthesizes only that voice's lines; everything else comes from the cache.

**Drama-3 costs:** about 30 GB of RAM and roughly 40 minutes per 100k characters it voices. In mixed mode it voices only the women's and the MC's dialogue, so a full book takes about 15–30 minutes.

## 5. Enhance the Drama-3 lines (your job)

Drama-3 takes direction from the text itself: `[a direction]` before words, `[sounds]` where they happen, and paired `<whisper>`/`<emphasis>`/`<soft>`/`<fast>`/`<slow>`/`<stress>`/`<forceful>` tags around a few words. Fitting tags make the heroine and the MC sound like they do in the scene, instead of reading every line in one tone. **Read `references/enhance.md` before the first entry**; it has the tag rules, a table of Vietnamese cues and the pitfalls.

Tags are **optional**. Most lines read well plain and get no entry; enhance only the lines where the scene calls for a specific delivery: an emotion shift, a whisper, a laugh or sigh the story mentions, a shout, a tease. There is no coverage target, and an empty or missing `enhance.txt` is fine.

You write the tags; no tool writes them. Put them in `enhance.txt` next to `script.txt`, one entry per line you enhance, using the line number from `script.txt`:

```text
L12: [bright, teasing] Sư huynh!
L14: [playful, mock-scolding] Mặt trời lên cao rồi mà huynh còn ngồi cứng đơ như bia mộ thế kia. [proud, lowering her voice] Xem muội lén tuồn được thứ gì <whisper>qua mắt mấy vị trưởng lão</whisper> thiện phòng này!
```

- Read through the lines a Drama-3 voice reads with the step 4 voices (in mixed mode, the women's lines **and the MC's dialogue**, `[ta]`/`[tôi]`), together with the narration around them. The story usually says how they speak (`thì thầm`, `cười khúc khích`, `nghẹn ngào`, `giọng khô khan` …); those are the lines worth an entry. Flirting and intimate scenes need tags the most; `references/enhance.md` has a section on them, and one on the MC.
- **The MC** is one person with the narration (VieNeu Thiện Minh), so keep his directions in the narrator's register: short, calm and consistent with his personality (`[dry, deadpan]`, `[low, firm]`, `[quiet, warm]`). He usually needs fewer and lighter tags than the heroine, and no sounds unless the prose has them.
- **Only add tags.** Never change a word or punctuation mark. When in doubt, leave the line plain: a wrong tag sounds worse than none.
- Directions are short English (1–5 words, at most 60 characters). Use sounds only where the story implies them, and paired tags only around a few words, never nested.
- **Sex scenes need sounds, not only directions.** Before a build, run `python3 .opencode/skills/audiobook/scripts/heat_sounds.py <script.txt>`: it reports what share of the heroine's heat lines carry a sound (`[moans]`, `[whimpers]`, `[gasps]`, `[pants]`) and exits 1 below 30%. Add `--apply` to fill the gaps from the narration around each line, then run `check`. `references/enhance.md` ("Intimate and spicy scenes") has the rules.
- Go through chapter 1 before the pilot, and the remaining chapters before the full volume (step 7), a chapter or two at a time.
- Validate after every round of edits:
  ```sh
  python3 -m viettts audiobook check <script.txt>
  ```
  `enhance:` findings name the line and the problem: changed words, an unsupported, unclosed or nested tag, an empty or overlong direction, a chunk over 300 bytes, or a stale entry whose script line was edited. Exit code 1 means not buildable, and the build refuses the same problems. Fix the entry and run `check` again.

The build uses an entry only for a line that Drama-3 voices (VieNeu would read the tags aloud). It never cuts inside a tag, closes and reopens a paired tag at a cut, and repeats the current direction (not a sound) on every later chunk of a long line. Changing an entry re-synthesizes only that line. If every take of a tagged chunk is rejected, the worker reads that chunk without tags and logs `trying without tags` in `build.log`. After a build, run `grep "without tags" <audiobook dir>/build.log`, then simplify or delete those entries.

## 6. Pilot chapter before a full volume (optional)

> This step is only used when creating a new volume of a new series and user need to pilot for character fit. Skip this unless user ask for pilot chapter

Build only chapter 1 first, verify it, and **ask the user to listen before going further**:

```sh
python3 -m viettts audiobook build <script.txt> --cast <audiobook dir>/cast.json --author "…" --chapters 1
python3 -m viettts audiobook verify <script.txt> --partial
```

The pilot is saved as `… (thử 1 chương).m4b`, so it never overwrites the full volume. Give the user its path and ask them to check:
- the heroine's voice and how it fits the character
- the narrator/MC voice
- the pacing, and any mispronounced names or words
- the heroine's and the MC's acting: emotions that fit the scene, and any tag that sounds wrong (a misplaced laugh or sigh, an odd whisper, or a tag spoken as words)
- any line read by the wrong person (ask for the sentence; you can find its line number in `script.txt`)

Then **stop and wait for their answer.** Apply what they say: fix speakers with an answers file, change voices in `cast.json`, or fix `enhance.txt` entries (then `check`). Run another pilot if voices or tags changed; only the changed lines are synthesized again. Start the full build only after an explicit OK. Chunks from the pilot are cached, so chapter 1 costs nothing again in the full build.

## 7. Full volume

Before starting, go through the remaining chapters for lines worth enhancing (step 5), then run `check`. Then run the same command without `--chapters` as a **background** command, and do not poll it; you will be notified when it finishes.

```sh
python3 -m viettts audiobook build <script.txt> --cast <audiobook dir>/cast.json --author "…"
```

- The volume comes from the story's folder name (`meimei_v2` → 2), and the series from the `@title` part before the first dash. So the book is named `<Series> vN - <Subtitle>.m4b`, e.g. `Mị Mị v2 - Khi Ngọn Núi Biết Lắng Nghe.m4b`. Pass `--volume N` only when the folder has no `_vN`, and `--series "…"` only to override the album tag.
- Right after starting it, give the user both progress commands in `bash` blocks, using the real script path, so they can check on it themselves:
  ```sh
  python3 -m viettts audiobook status <script.txt>      # cache counts, % done, ETA, outputs
  tail -f <audiobook dir>/build.log                 # live log
  ```
- To see progress yourself, run `python3 -m viettts audiobook status <script.txt>` once. It shows cache counts, the last lines of `build.log` (percent, ETA, minutes of audio) and existing outputs.
- A failed or interrupted build resumes from the cache: rerun the same command. Editing script lines only re-synthesizes those lines.
- The build stops on `[?]` lines. Use `--unknown narrator` only if the user accepts reading them in the narrator's voice.
- Afterwards, record what you learned about the female voice (retries, repairs, how it fits) with `python3 -m viettts voice note <id> "<note>"`; notes stay in voice.json, not the compact voices table.

### Queuing several volumes

Only one Drama-3 build should run at a time (about 30 GB of RAM). To run several volumes, verifies and copies one after another, write one shell script that runs them in sequence (`build A; verify A; build B; verify B; …`) and start it as a single **background** command. Do not poll it.

- **Never wait on another build with `while kill -0 <pid>`.** A build started as a background command leaves its wrapper shell as a **zombie** (`ps` shows state `Z`, `<defunct>`) after it finishes, and `kill -0` still succeeds on a zombie. The wait loop then spins forever and the whole queue looks stuck, with no log and nothing built.
- If a build is still running and you need to start the queue behind it, wait on its real state instead. Poll for the build process by command line (`pgrep -f "viettts audiobook build"`), which does not match a zombie, or check that the target `.m4b` exists. The simplest option is to start the queue only after the running build's completion notice arrives.
- If a queue seems stuck, check `ps -p <pid> -o pid,stat,command` before anything else. State `Z` means a zombie: kill the queue script (`pkill -f queue.sh`), remove the wait loop and start it again. A finished build resumes from the cache, so nothing is lost.
- Put each build's output in its own file and have the script print the `verify` result, the `m4b` path and the `grep -c "without tags" <dir>/build.log` count per volume, so one notice reports everything.

## 8. Verify and report

```sh
python3 -m viettts audiobook verify <script.txt>        # add --partial after a --chapters or --only build
```

It checks the codec, that the chapters match the script, the tags, `media_type=2`, the cover, and that no silence is longer than 2.5 s.
If the silence check fails (usually Drama-3 copying pauses from a breathy reference), run `python3 -m viettts audiobook repair <script.txt> --dry-run` first. Without `--dry-run`, it deletes the cached chunks that contain a pause over 1.5 s. **After it finishes**, rerun the build; never run repair and build in parallel. 
The worker retries such takes up to four times and shortens pauses inside chunks, so a second repair is rarely needed. If one reference voice keeps causing this, suggest a cleaner reference to the user, for example `make-ref` from a VieNeu voice. 
Report the M4B path, its duration and size, the voices used, how many review answers you changed from the rules' guesses, and how many Drama-3 lines you enhanced.

To add sound effects afterwards (optional, ask user first), use the **sfx** skill: it mixes a second `(SFX)` M4B and keeps this one.
