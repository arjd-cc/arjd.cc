#!/usr/bin/env python3
"""Learning goals tracker — a plain-text checklist database for self-study.

Data lives in goals/*.yaml (one file per goal) and logs/sessions.csv
(append-only study log). This script reads and updates them.

Run `python3 track.py --help` for commands.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent
GOALS_DIR = ROOT / "goals"
SESSIONS_FILE = ROOT / "logs" / "sessions.csv"
PROGRESS_FILE = ROOT / "PROGRESS.md"

GOAL_STATUSES = ("planned", "active", "paused", "done")
ITEM_STATUSES = ("todo", "doing", "done", "skip")
STATUS_MARK = {"todo": "[ ]", "doing": "[~]", "done": "[x]", "skip": "[-]"}
SESSION_FIELDS = ["date", "goal", "minutes", "item", "note"]


# ---------------------------------------------------------------- storage

class _Dumper(yaml.SafeDumper):
    """Block-style YAML that keeps key order and indents lists under keys."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)

    def ignore_aliases(self, data):
        return True


def _str_presenter(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str_presenter)


class Goal:
    def __init__(self, path: Path, data: dict):
        self.path = path
        self.data = data

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def title(self) -> str:
        return self.data.get("title", self.id)

    @property
    def status(self) -> str:
        return self.data.get("status", "planned")

    @property
    def priority(self) -> int:
        return int(self.data.get("priority", 99))

    @property
    def milestones(self) -> list[dict]:
        return self.data.get("milestones") or []

    def items(self):
        for ms in self.milestones:
            for item in ms.get("items") or []:
                yield ms, item

    def save(self) -> None:
        text = yaml.dump(self.data, Dumper=_Dumper, sort_keys=False,
                         allow_unicode=True, width=100)
        self.path.write_text(text, encoding="utf-8")


def item_status(item: dict) -> str:
    return item.get("status", "todo")


def load_goals() -> list[Goal]:
    goals = []
    for path in sorted(GOALS_DIR.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        goals.append(Goal(path, data))
    # active first, then paused/planned, done last
    order = {"active": 0, "paused": 1, "planned": 2, "done": 3}
    goals.sort(key=lambda g: (order.get(g.status, 9), g.priority, g.id))
    return goals


def find_goal(goals: list[Goal], goal_id: str) -> Goal:
    for g in goals:
        if g.id == goal_id:
            return g
    sys.exit(f"Unknown goal '{goal_id}'. Known: {', '.join(g.id for g in goals)}")


def find_item(goals: list[Goal], item_id: str):
    """Look up an item by its (globally unique) id. Returns (goal, milestone, item)."""
    for g in goals:
        for ms, item in g.items():
            if item.get("id") == item_id:
                return g, ms, item
    sys.exit(f"Unknown item '{item_id}'. Try: track.py show <goal>")


def load_sessions() -> list[dict]:
    if not SESSIONS_FILE.exists():
        return []
    with SESSIONS_FILE.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- helpers

def counts(items) -> tuple[int, int]:
    """(done, total) where skipped items don't count toward total."""
    done = total = 0
    for item in items:
        st = item_status(item)
        if st == "skip":
            continue
        total += 1
        done += st == "done"
    return done, total


def pct(done: int, total: int) -> float:
    return 100.0 * done / total if total else 0.0


def bar(done: int, total: int, width: int = 20) -> str:
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def goal_minutes(sessions: list[dict]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for s in sessions:
        try:
            out[s["goal"]] += int(s["minutes"])
        except (KeyError, ValueError):
            pass
    return out


def fmt_hours(minutes: int) -> str:
    return f"{minutes / 60:.1f}h"


def parse_date(value: str | None) -> dt.date:
    return dt.date.fromisoformat(value) if value else dt.date.today()


def next_items(goal: Goal, n: int):
    """In-progress items first, then the next todo items in file order."""
    doing = [(ms, it) for ms, it in goal.items() if item_status(it) == "doing"]
    todo = [(ms, it) for ms, it in goal.items() if item_status(it) == "todo"]
    return (doing + todo)[:n]


def streak(sessions: list[dict], today: dt.date) -> int:
    days = {s["date"] for s in sessions if s.get("date")}
    count, day = 0, today
    if day.isoformat() not in days:  # streak still alive if you studied yesterday
        day -= dt.timedelta(days=1)
    while day.isoformat() in days:
        count += 1
        day -= dt.timedelta(days=1)
    return count


# ---------------------------------------------------------------- commands

def cmd_list(args) -> None:
    goals = load_goals()
    minutes = goal_minutes(load_sessions())
    for g in goals:
        if not args.all and g.status in ("done",):
            continue
        done, total = counts(it for _, it in g.items())
        print(f"P{g.priority}  {g.id:<16} {bar(done, total)} {pct(done, total):5.1f}%  "
              f"{done:>3}/{total:<3}  {fmt_hours(minutes.get(g.id, 0)):>7}  "
              f"[{g.status}]  {g.title}")


def cmd_show(args) -> None:
    goals = load_goals()
    g = find_goal(goals, args.goal)
    done, total = counts(it for _, it in g.items())
    print(f"{g.title}  [{g.status}]  {done}/{total} ({pct(done, total):.1f}%)")
    if g.data.get("target"):
        print(f"Target: {g.data['target']}")
    for ms in g.milestones:
        items = ms.get("items") or []
        d, t = counts(items)
        if args.milestone and ms.get("id") != args.milestone:
            continue
        print(f"\n## {ms.get('title', ms.get('id'))}  ({d}/{t})  [{ms.get('id')}]")
        if args.collapse and t and d == t and not args.milestone:
            continue
        for it in items:
            st = item_status(it)
            if args.open and st in ("done", "skip"):
                continue
            extra = f"  ({it['done_on']})" if it.get("done_on") else ""
            print(f"  {STATUS_MARK.get(st, '[?]')} {it['id']:<22} {it.get('title', '')}{extra}")


def cmd_next(args) -> None:
    goals = load_goals()
    targets = [find_goal(goals, args.goal)] if args.goal else \
        [g for g in goals if g.status == "active"]
    for g in targets:
        print(f"{g.title}")
        picks = next_items(g, args.n)
        if not picks:
            print("  Nothing left — mark the goal done? 🎉")
        for ms, it in picks:
            print(f"  {STATUS_MARK[item_status(it)]} {it['id']:<22} "
                  f"{it.get('title', '')}   — {ms.get('title', '')}")
        print()


def _set_status(item_ids: list[str], status: str, date: str | None) -> None:
    goals = load_goals()
    touched: dict[Path, Goal] = {}
    for item_id in item_ids:
        g, ms, it = find_item(goals, item_id)
        it["status"] = status
        if status == "done":
            it["done_on"] = parse_date(date)
        else:
            it.pop("done_on", None)
        if status == "todo":
            it.pop("status")
        if status == "doing" and g.status == "planned":
            g.data["status"] = "active"
        touched[g.path] = g
        print(f"{STATUS_MARK[status]} {item_id}  {it.get('title', '')}")
    for g in touched.values():
        g.save()


def cmd_done(args):
    _set_status(args.items, "done", args.date)


def cmd_start(args):
    _set_status(args.items, "doing", None)


def cmd_todo(args):
    _set_status(args.items, "todo", None)


def cmd_skip(args):
    _set_status(args.items, "skip", None)


def cmd_goal(args) -> None:
    goals = load_goals()
    g = find_goal(goals, args.goal)
    g.data["status"] = args.status
    g.save()
    print(f"{g.id} → {args.status}")


def cmd_log(args) -> None:
    goals = load_goals()
    find_goal(goals, args.goal)
    if args.item:
        find_item(goals, args.item)
    SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    new_file = not SESSIONS_FILE.exists() or SESSIONS_FILE.stat().st_size == 0
    with SESSIONS_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SESSION_FIELDS)
        if new_file:
            w.writeheader()
        w.writerow({"date": parse_date(args.date).isoformat(), "goal": args.goal,
                    "minutes": args.minutes, "item": args.item or "",
                    "note": args.note or ""})
    print(f"Logged {args.minutes} min on {args.goal}.")


def cmd_stats(args) -> None:
    sessions = load_sessions()
    today = dt.date.today()
    week_ago = today - dt.timedelta(days=6)
    total = goal_minutes(sessions)
    week = goal_minutes([s for s in sessions
                         if s.get("date") and dt.date.fromisoformat(s["date"]) >= week_ago])
    print(f"Study streak: {streak(sessions, today)} day(s)")
    print(f"{'goal':<16} {'last 7d':>8} {'all time':>9}")
    for gid in sorted(set(total) | set(week)):
        print(f"{gid:<16} {fmt_hours(week.get(gid, 0)):>8} {fmt_hours(total.get(gid, 0)):>9}")
    if not sessions:
        print("(no sessions yet — use: track.py log <goal> <minutes>)")


def render_progress(goals: list[Goal], sessions: list[dict]) -> str:
    today = dt.date.today()
    minutes = goal_minutes(sessions)
    out = ["# Progress", "",
           f"_Generated by `track.py report` on {today.isoformat()}. "
           "Do not edit by hand._", "",
           f"**Study streak:** {streak(sessions, today)} day(s)", "",
           "| P | Goal | Status | Progress | Done | Time |",
           "|---|------|--------|----------|------|------|"]
    for g in goals:
        d, t = counts(it for _, it in g.items())
        out.append(f"| {g.priority} | [{g.title}](#{g.id}) | {g.status} | "
                   f"`{bar(d, t, 15)}` {pct(d, t):.0f}% | {d}/{t} | "
                   f"{fmt_hours(minutes.get(g.id, 0))} |")
    for g in goals:
        d, t = counts(it for _, it in g.items())
        out += ["", f'<a id="{g.id}"></a>', f"## {g.title}", "",
                f"Status: **{g.status}** · {d}/{t} items ({pct(d, t):.0f}%) · "
                f"{fmt_hours(minutes.get(g.id, 0))} logged"]
        if g.data.get("target"):
            out += ["", f"Target: {g.data['target']}"]
        out += ["", "| Milestone | Progress | Done |", "|---|---|---|"]
        for ms in g.milestones:
            md, mt = counts(ms.get("items") or [])
            out.append(f"| {ms.get('title', ms.get('id'))} | `{bar(md, mt, 10)}` | {md}/{mt} |")
        picks = next_items(g, 5) if g.status == "active" else []
        if picks:
            out += ["", "**Up next:**", ""]
            out += [f"- {'🔄 ' if item_status(it) == 'doing' else ''}{it.get('title', it['id'])} "
                    f"(`{it['id']}`)" for _, it in picks]
    return "\n".join(out) + "\n"


def cmd_report(args) -> None:
    PROGRESS_FILE.write_text(render_progress(load_goals(), load_sessions()), encoding="utf-8")
    print(f"Wrote {PROGRESS_FILE.relative_to(ROOT)}")


def cmd_validate(args) -> int:
    errors = []
    seen: dict[str, str] = {}
    goal_ids = set()
    for g in load_goals():
        where = g.path.name
        if "id" not in g.data:
            errors.append(f"{where}: missing goal id")
            continue
        if g.id in goal_ids:
            errors.append(f"{where}: duplicate goal id '{g.id}'")
        goal_ids.add(g.id)
        if g.status not in GOAL_STATUSES:
            errors.append(f"{where}: bad goal status '{g.status}'")
        for ms in g.milestones:
            if "id" not in ms:
                errors.append(f"{where}: milestone without id ({ms.get('title')})")
            for it in ms.get("items") or []:
                iid = it.get("id")
                if not iid:
                    errors.append(f"{where}: item without id ({it.get('title')})")
                    continue
                if iid in seen:
                    errors.append(f"{where}: duplicate item id '{iid}' (also in {seen[iid]})")
                seen[iid] = where
                if item_status(it) not in ITEM_STATUSES:
                    errors.append(f"{where}: {iid} has bad status '{item_status(it)}'")
    for n, s in enumerate(load_sessions(), start=2):
        if s.get("goal") not in goal_ids:
            errors.append(f"sessions.csv line {n}: unknown goal '{s.get('goal')}'")
        if s.get("item") and s["item"] not in seen:
            errors.append(f"sessions.csv line {n}: unknown item '{s['item']}'")
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


# ---------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Learning goals tracker")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list", help="overview of all goals")
    s.add_argument("-a", "--all", action="store_true", help="include finished goals")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("show", help="full checklist for one goal")
    s.add_argument("goal")
    s.add_argument("-m", "--milestone", help="only this milestone id")
    s.add_argument("-o", "--open", action="store_true", help="hide done/skipped items")
    s.add_argument("-c", "--collapse", action="store_true", help="collapse finished milestones")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("next", help="what to study next")
    s.add_argument("goal", nargs="?")
    s.add_argument("-n", type=int, default=5)
    s.set_defaults(func=cmd_next)

    for name, func, help_ in (("done", cmd_done, "mark item(s) done"),
                              ("start", cmd_start, "mark item(s) in progress"),
                              ("todo", cmd_todo, "reset item(s) to todo"),
                              ("skip", cmd_skip, "skip item(s) (excluded from %)")):
        s = sub.add_parser(name, help=help_)
        s.add_argument("items", nargs="+", metavar="item_id")
        if name == "done":
            s.add_argument("-d", "--date", help="YYYY-MM-DD (default today)")
        s.set_defaults(func=func)

    s = sub.add_parser("goal", help="set a goal's status")
    s.add_argument("goal")
    s.add_argument("status", choices=GOAL_STATUSES)
    s.set_defaults(func=cmd_goal)

    s = sub.add_parser("log", help="log a study session")
    s.add_argument("goal")
    s.add_argument("minutes", type=int)
    s.add_argument("-i", "--item", help="item id you worked on")
    s.add_argument("-n", "--note")
    s.add_argument("-d", "--date", help="YYYY-MM-DD (default today)")
    s.set_defaults(func=cmd_log)

    s = sub.add_parser("stats", help="time spent and streak")
    s.set_defaults(func=cmd_stats)

    s = sub.add_parser("report", help="regenerate PROGRESS.md")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("validate", help="check data files for mistakes")
    s.set_defaults(func=cmd_validate)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
