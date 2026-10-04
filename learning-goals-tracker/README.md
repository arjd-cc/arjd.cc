# Learning Goals Tracker

A personal checklist database for long, self-directed learning goals.
Everything is plain text (YAML + CSV) so it diffs nicely in git, and a small
Python CLI updates it for you.

**Current focus**

1. 🇯🇵 **Japanese**: JLPT N5, then N4, using Genki I and then Genki II
2. 📐 **Precalculus**: OpenStax Precalculus 2e, then Calculus, Linear Algebra and Probability as prep for a Data Science / AI PhD

See **[PROGRESS.md](PROGRESS.md)** for the dashboard.

## Layout

```
goals/                 one YAML file per goal (the "database")
  01-japanese-jlpt.yaml
  02-precalculus.yaml
  03-calculus.yaml       (planned)
  04-math-for-ai.yaml    (planned: linear algebra, probability, stats, MML)
logs/sessions.csv      append-only study log (date, goal, minutes, item, note)
templates/goal-template.yaml   copy this to add a new goal
track.py               the CLI
PROGRESS.md            generated dashboard (track.py report)
```

## Setup

```bash
pip install -r requirements.txt     # just PyYAML
python3 track.py list
```

## Daily use

```bash
python3 track.py next                    # what to study next on every active goal
python3 track.py next precalc -n 10

python3 track.py start pc-1.1            # mark in progress  [~]
python3 track.py done pc-1.1             # mark done         [x]  (records today's date)
python3 track.py done g1-l01-vocab g1-l01-grammar -d 2026-10-05   # several at once, backdated
python3 track.py skip alg-exponents      # already know it   [-]  (excluded from %)
python3 track.py todo pc-1.1             # undo

python3 track.py log precalc 50 -i pc-1.1 -n "odd exercises 1-39"   # log a study session
python3 track.py stats                   # hours per goal (last 7 days / all time) + streak

python3 track.py show jlpt               # full checklist
python3 track.py show jlpt -o            # only open items
python3 track.py show jlpt -m genki-1    # one milestone
python3 track.py list -a                 # overview including finished goals
python3 track.py goal calculus active    # change goal status: planned|active|paused|done

python3 track.py report                  # regenerate PROGRESS.md
python3 track.py validate                # check ids, statuses, log rows
```

Then commit:

```bash
python3 track.py report && git add -A && git commit -m "study: precalc 1.1" && git push
```

## Data model

```yaml
id: precalc                  # goal id, used on the command line
title: Precalculus (OpenStax Precalculus 2e)
priority: 2                  # 1 = most important
status: active               # planned | active | paused | done
target: ...                  # free text: what "finished" means / exam date
why: ...                     # motivation, worth re-reading on bad days
resources:
  - name: OpenStax Precalculus 2e
    url: https://openstax.org/details/books/precalculus-2e
milestones:
  - id: pc-ch01
    title: Ch. 1 — Functions
    items:
      - id: pc-1.1           # must be unique across ALL goals
        title: 1.1 Functions and Function Notation
        status: done         # todo (default, can be omitted) | doing | done | skip
        done_on: 2026-10-05
        notes: anything you like
```

You can freely add keys like `notes`, `method` or `link` to any goal, milestone or item.
The CLI keeps them, but it doesn't keep YAML comments, so put notes in a `notes:` field.

### Adding a goal

1. `cp templates/goal-template.yaml goals/05-my-new-goal.yaml`
2. Fill it in, giving it a unique `id` and unique item ids (a short prefix like `py-` helps).
3. `python3 track.py validate`

## How the tracks are structured

**Japanese (`jlpt`)**: Foundations (kana is already marked done), then **Genki I L1–12**,
then **N5 exam prep**, then **Genki II L13–23**, then **N4 exam prep**. Every Genki lesson
has six items: vocabulary, grammar, dialogue, workbook, 読み書き (reading/writing) and a
review. The JLPT runs twice a year, usually on the first Sunday of July and of December.
Registration closes months before the exam, so check your local test site early.

**Precalculus (`precalc`)**: an optional algebra refresher (skip what you know), then one
item for each section of all 12 chapters of OpenStax Precalculus 2e, plus a review item at the
end of each chapter. Suggested method: read the section, work the examples yourself, do the
odd-numbered exercises (the answers are in the back), and only mark the section done once
you can solve them without looking.

**Next up (`calculus`, `math-ai`)**: these are planned and only broken down to chapter or topic
level. When you start one, run `track.py goal <id> active` and split its chapters into sections.
