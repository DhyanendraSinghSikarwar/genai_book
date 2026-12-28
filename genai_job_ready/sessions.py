#!/usr/bin/env python3
"""Keeps a tutor's sessions, history and notes right. The tutor runs it; the learner never has to.

  python3 sessions.py start LIST                         where we are, what is next, what to repeat
  python3 sessions.py finish LIST SESSION --covered ".." [--doubts ".."] [--hard ".."]
  python3 sessions.py unfinished LIST SESSION --covered ".." --left ".." --resume ".." [--doubts ..] [--hard ..]
  python3 sessions.py understood LIST "concept"          a hard point is clear now
  python3 sessions.py mark QUESTION weak|okay|confident [--topic ".."]     (interviews)
  python3 sessions.py save "message"                     save everything to the private notes repository

LIST is cases, interviews, interviews2 or genai. Several points in one option: separate them with ";".
Add --date 2027-01-31 to any command to act as if it were that day.
Add --learner NAME when the private notes have more than one learner. Each has a folder of their own.

The lists beside this file are the plan and hold nothing about the learner. Progress, history and notes go
only into a private repository, which this script finds by its file named .tutor-notes. That file names the
learners, one on each line. With no name in it, there is one learner and no folder for them.
"""
import argparse, datetime as D, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LISTS = {
    # list: (plan beside this file, folder of this tutor in the private notes, its own copy of the plan)
    "cases": ("SESSIONS_case_studies.md", "case-studies", "sessions.md"),
    "interviews": ("SESSIONS_interviews.md", "interviews", "sessions.md"),
    "interviews2": ("SESSIONS_interviews_round2.md", "interviews", "sessions_round2.md"),
    "genai": ("SESSIONS.md", "genai", "sessions.md"),
}
WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
AGAIN = {"weak": 1, "okay": 7, "confident": 30}  # days until a question comes back
MARKER = ".tutor-notes"


def find_notes():
    """The private repository: this folder's neighbours, or a folder above or below where we stand."""
    tries, d = [os.environ.get("STUDY_NOTES", "")], os.getcwd()
    while True:
        tries.append(d)
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    for base in (os.path.dirname(os.path.dirname(HERE)), os.getcwd(), os.path.dirname(os.getcwd()), "/home/user", "/home/claude"):
        if os.path.isdir(base):
            tries += [os.path.join(base, x) for x in sorted(os.listdir(base))]
    return next((t for t in tries if t and os.path.exists(os.path.join(t, MARKER))), None)


NOTES = find_notes()
NO_NOTES = ("NO PRIVATE NOTES: the private notes repository isn't open in this session, so nothing can be saved. Tell the learner now. "
            "Teach anyway, and at the end show them the full record to keep.")


def learners():
    return [x.strip() for x in read(os.path.join(NOTES, MARKER)).split("\n") if x.strip() and not x.startswith("#")] if NOTES else []


WHO = ""  # the learner of this session, as named in the private notes


def who(name):
    """Never guesses: one learner's notes must not land in another's folder."""
    global WHO
    names = learners()
    if not names:
        return
    ask = f"ASK FIRST, before anything else: \"Are you {' or '.join(names)}?\" Then run this again with --learner NAME."
    if not name:
        sys.exit(ask)
    hit = [n for n in names if n.lower() == name.strip().lower()]
    if not hit:
        sys.exit(f"No learner called {name} here. " + ask)
    WHO = hit[0]


def place(lst, name):
    return os.path.join(NOTES, LISTS[lst][1], WHO, name)


def today(a):
    if a.date:
        return D.date.fromisoformat(a.date)
    return (D.datetime.now(D.timezone.utc) + D.timedelta(hours=5, minutes=30)).date()  # India


def show(d):
    return f"{WD[d.weekday()]} {d.day} {MON[d.month - 1]} {d.year}"


def parse(s):
    _, day, mon, year = s.split()
    return D.date(int(year), MON.index(mon) + 1, int(day))


def cell(s):
    return " ".join(s.replace("|", "/").split())


def bullets(s):
    return [cell(x) for x in (s or "").split(";") if x.strip()]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(s)
    os.replace(p + ".tmp", p)


def table_rows(p, first):
    if not (NOTES and os.path.exists(p)):
        return []
    return [[c.strip() for c in l.strip().strip("|").split("|")] for l in read(p).split("\n") if re.match(first, l)]


class Plan:
    """Session | Date | Topic | Teach from | What it covers | Notes file | Why it matters, plus Done in the private copy."""

    def __init__(self, name):
        if name not in LISTS or not os.path.exists(os.path.join(HERE, LISTS[name][0])):
            have = [k for k, v in LISTS.items() if os.path.exists(os.path.join(HERE, v[0]))]
            sys.exit(f"No list called {name} here. Use one of: {', '.join(have)}")
        plan = os.path.join(HERE, LISTS[name][0])
        text = read(plan)
        self.name = name
        self.path = place(name, LISTS[name][2]) if NOTES else None
        self.days = [WD.index(x) for x in re.search(r"^Days: (.+)$", text, re.M).group(1).split(", ")]
        self.start = min(parse(r[1]) for r in self.table(text))
        self.new = not (NOTES and os.path.exists(self.path))
        self.rows = self.table(text if self.new else read(self.path))
        if WHO:  # the plan names a notes file; each learner has their own
            top = LISTS[name][1] + "/"
            for r in self.rows:
                r[5] = r[5].replace(f"{top}{WHO}/", top).replace(top, f"{top}{WHO}/")

    @staticmethod
    def table(text):
        rows = [[c.strip() for c in re.sub(r"^\| | \|$", "", l.rstrip()).split(" | ")] for l in text.split("\n") if re.match(r"^\| \d+[a-z]* \|", l)]
        if "| Done |" not in text:
            rows = [r + [""] * (8 - len(r)) for r in rows]   # a public list, with or without the reasons
        bad = [r[0] for r in rows if len(r) != 8]
        if bad or not rows:
            sys.exit(f"The session table is damaged near session {bad[:3]}. Nothing was changed.")
        return rows

    def find(self, sid):
        for i, r in enumerate(self.rows):
            if r[0] == str(sid):
                return i
        sys.exit(f"There is no session {sid}.")

    def next(self):
        return next((i for i, r in enumerate(self.rows) if not r[7]), None)

    def replan(self, first):
        """Every session that isn't done takes the next class day."""
        d = max(first, self.start)
        for r in self.rows:
            if r[7]:
                continue
            while d.weekday() not in self.days:
                d += D.timedelta(1)
            r[1] = show(d)
            d += D.timedelta(1)

    def save(self):
        if not NOTES:
            return
        n, done = self.next(), sum(1 for r in self.rows if r[7] and not r[7].endswith("part"))
        nxt = f"{self.rows[n][0]}, {self.rows[n][1]}" if n is not None else "all done"
        head = (f"# Sessions: {self.name}\n\nTotal: {len(self.rows)}. Done: {done}. Left: {sum(1 for r in self.rows if not r[7])}. Next: {nxt}. Last session: {self.rows[-1][1]}.\n\n"
                "| Session | Date | Topic | Teach from | What it covers | Notes file | Why it matters | Done |\n" + "| --- " * 8 + "|\n")
        write(self.path, head + "".join("| " + " | ".join(r) + " |\n" for r in self.rows))


def questions():
    return table_rows(place("interviews", "question_marks.md") if NOTES else "", r"^\| B\d")


def due(day):
    order = {"weak": 0, "okay": 1, "confident": 2}
    q = [x for x in questions() if x[4] != "done" and parse(x[4]) <= day]
    return sorted(q, key=lambda x: (order[x[2]], parse(x[3])))


def hard(lst):
    return table_rows(place(lst, "still_hard.md") if NOTES else "", r"^\| (?!Concept|---)")


def write_hard(lst, rows):
    write(place(lst, "still_hard.md"), "# Still hard\n\nConcepts that were not clear yet. The tutor explains each one again, in another way, until it is.\n\n"
          "| Concept | From session | Since |\n| --- | --- | --- |\n" + "".join("| " + " | ".join(r) + " |\n" for r in rows) + ("" if rows else "\nNothing right now.\n"))


def log(plan, row, day, a, result):
    entry = [f"## {show(day)}, session {row[0]}: {re.sub('[*]', '', row[2])}", f"- Result: {result}"]
    for head, val in (("Covered", a.covered), ("Left", getattr(a, "left", "")), ("Start next time from", getattr(a, "resume", "")),
                      ("Doubts", a.doubts), ("Not clear yet", a.hard)):
        if bullets(val):
            entry.append(f"- {head}: " + "; ".join(bullets(val)))
    if not NOTES:
        return print("RECORD TO KEEP:\n" + "\n".join(entry) + "\n")
    path = place(plan.name, "history.md")
    old = read(path) if os.path.exists(path) else "# History\n\nNewest first. The tutor writes here after every session and reads it before the next.\n"
    top, sep, rest = old.partition("\n## ")
    write(path, top.rstrip("\n") + "\n\n" + "\n".join(entry) + "\n" + (("\n## " + rest) if sep else ""))
    rows = hard(plan.name)
    new = [[x, row[0], show(day)] for x in bullets(a.hard) if not any(r[0].lower() == x.lower() for r in rows)]
    if new:
        write_hard(plan.name, rows + new)


def tell(plan, i):
    r = plan.rows[i]
    print(f"Session {r[0]}, {r[1]}: {re.sub('[*]', '', r[2])}\n  Teach from: {r[3]}\n  Covers: {r[4]}\n  Private notes: {r[5]}" + (f"\n  Why it matters: {re.sub('[*]', '', r[6])}" if r[6] else ""))


def git(*args, check=False):
    p = subprocess.run(["git", "-C", NOTES, *args], capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-400:])
    return p


def sync():
    """Get the newest history. Says so when it can't."""
    if git("fetch", "-q", "origin", "main").returncode:
        return "WARNING: GitHub can't be reached, so the history may be old."
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD").returncode and git("merge", "-q", "--ff-only", "origin/main").returncode:
        return "WARNING: the private notes here differ from main. Bring in main before you teach, or the history may be old."
    if git("ls-remote", "--exit-code", "--heads", "origin", "unsaved-session").returncode == 0:
        return "WARNING: an earlier session is only on the branch unsaved-session. Merge it into main first."
    return "The history is up to date."


def cmd_start(a):
    print(sync() if NOTES else NO_NOTES)
    if WHO:
        print(f"Learner: {WHO}. Read and write only this learner's folder, {LISTS[a.list][1]}/{WHO}.")
    plan, day = Plan(a.list), today(a)
    n = plan.next()
    print(f"Today in India: {show(day)}")
    if NOTES and os.path.exists(place(a.list, "history.md")):
        for e in ("\n" + read(place(a.list, "history.md"))).split("\n## ")[1:3]:
            print("\n## " + e.strip())
    if n is None:
        return print("\nEvery session is done.")
    late = [r for r in plan.rows if not r[7] and parse(r[1]) < day]
    if late and NOTES:
        held = any(r[7].startswith(show(day)) for r in plan.rows)
        plan.replan(day + D.timedelta(held))
        plan.save()
        print(f"\nFIRST CLASS: this learner starts today, so the dates of the plan start today. The last session is on {plan.rows[-1][1]}." if plan.new else f"\nBEHIND: {len(late)} planned session(s) did not happen. I moved every open session. Tell the learner, "
              f"and that the last one is now on {plan.rows[-1][1]}.")
    print("\nNEXT")
    tell(plan, n)
    if n + 1 < len(plan.rows):
        print("AFTER THAT")
        tell(plan, n + 1)
    half = sum(r[7].endswith("part") for r in plan.rows)
    print(f"\n{sum(1 for r in plan.rows if r[7]) - half} of {len(plan.rows)} sessions finished" + (f", {half} stopped halfway" if half else "") + f". Last session: {plan.rows[-1][1]}")
    must(plan)
    h = hard(a.list)
    if h:
        print(f"\nSTILL HARD ({len(h)}). Come back to the oldest first:")
        for x in h[:5]:
            print(f"  {x[0]} (from session {x[1]})")
    if a.list.startswith("interviews") and NOTES:
        q, d = questions(), due(day)
        print("\nQuestions asked: {}. Confident: {}, okay: {}, weak: {}.".format(len(q), *(sum(x[2] == k for x in q) for k in ("confident", "okay", "weak"))))
        if d:
            print(f"ASK AGAIN TODAY ({len(d)} due):")
            for x in d[:4]:
                print(f"  {x[0]} ({x[2]}): {x[1]}")


def must(plan):
    """The must-do group has a date of its own, so say where it ends now."""
    m = [r for r in plan.rows if "Must do." in r[6]]
    if m and not m[-1][7]:
        print(f"Must-do sessions end on {m[-1][1]}")


def after(plan, day):
    plan.replan(day + D.timedelta(1))
    plan.save()
    if plan.next() is not None:
        print("Next: ", end="")
        tell(plan, plan.next())
    print(f"Total sessions: {len(plan.rows)}. Last session: {plan.rows[-1][1]}")
    must(plan)


def open_row(a):
    plan = Plan(a.list)
    i = plan.find(a.session)
    if plan.rows[i][7]:
        sys.exit(f"Session {a.session} is already marked: {plan.rows[i][7]}")
    return plan, i, today(a)


def cmd_finish(a):
    plan, i, day = open_row(a)
    row = plan.rows[i]
    row[1] = row[7] = show(day)
    log(plan, row, day, a, "finished")
    after(plan, day)
    print("In Goal Tracker: mark this session done.")


def cmd_unfinished(a):
    plan, i, day = open_row(a)
    row = plan.rows[i]
    num, let = re.match(r"(\d+)([a-z]*)", row[0]).groups()
    new = num + (chr(ord(let) + 1) if let else "b")
    row[1], row[7] = show(day), show(day) + ", part"
    topic = re.sub(r", continued$", "", row[2]) + ", continued"
    plan.rows.insert(i + 1, [new, row[1], topic, row[3], "What was left: " + "; ".join(bullets(a.left)), row[5], row[6], ""])
    log(plan, row, day, a, f"not finished, goes on as session {new}")
    after(plan, day)
    print(f"Added session {new}. In Goal Tracker: open this session and tap Not finished. It moves the later sessions and the end date.")


def cmd_understood(a):
    rows = hard(a.list)
    left = [r for r in rows if r[0].lower() != cell(a.concept).lower()]
    if len(left) == len(rows):
        return print("That point isn't in still_hard.md, so there is nothing to clear. Write the answer in the notes file.")
    write_hard(a.list, left)
    print(f"Cleared. {len(left)} hard point(s) left.")


def cmd_mark(a):
    if not re.match(r"^B\d+P\d+-Q\d+$", a.question):
        sys.exit("Write the question like B1P03-Q2.")
    if not NOTES:
        return print(f"RECORD TO KEEP: {a.question} {a.level}")
    day, q = today(a), questions()
    old = next((x for x in q if x[0] == a.question), None)
    topic = cell(a.topic or (old[1] if old else ""))
    if not topic:
        sys.exit("Give the topic the first time, with --topic.")
    # confident twice, and it stops coming back
    again = "done" if a.level == "confident" and old and old[2] == "confident" else show(day + D.timedelta(AGAIN[a.level]))
    new = [a.question, topic, a.level, show(day), again]
    q = [new if x is old else x for x in q] if old else q + [new]
    write(place("interviews", "question_marks.md"), "# Interview questions so far\n\nB1P03-Q2 means Book 1, Part 3, question 2.\n\nweak: comes back next session. okay: after a week. confident: answered well "
          "without help, checked once more after a month.\n\nConfident: {} of {} asked.\n\n".format(sum(x[2] == "confident" for x in q), len(q))
          + "| Question | Topic | Mark | Last asked | Ask again |\n| --- | --- | --- | --- | --- |\n" + "".join("| " + " | ".join(x) + " |\n" for x in q))
    print(f"{a.question}: {a.level}, " + ("no need to ask again" if again == "done" else f"ask again on {again}"))


def cmd_save(a):
    if not NOTES:
        sys.exit(NO_NOTES)
    git("add", "-A", check=True)
    if git("diff", "--cached", "--quiet").returncode:
        who = [] if git("config", "user.email").stdout.strip() else ["-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com"]
        git(*who, "commit", "-q", "-m", a.message, check=True)
    for _ in range(3):
        if git("fetch", "-q", "origin", "main").returncode == 0 and git("merge-base", "--is-ancestor", "origin/main", "HEAD").returncode:
            if git("rebase", "-q", "origin/main").returncode:
                git("rebase", "--abort")
                break
        if git("push", "-q", "origin", "HEAD:refs/heads/main").returncode == 0:
            return print("SAVED on main in the private notes.")
    for b in ("unsaved-session", git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()):
        if b not in ("", "HEAD", "main") and git("push", "-q", "origin", f"HEAD:refs/heads/{b}").returncode == 0:
            sys.exit(f"SAVED ONLY on the branch {b}, not on main. Tell the learner, and merge it into main before the next session.")
    sys.exit("NOT SAVED to GitHub. It is only on this computer. Tell the learner, and show them the record to keep.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *names):
        s = sub.add_parser(name)
        s.set_defaults(fn=fn)
        s.add_argument("--date")
        s.add_argument("--learner", default="")
        for n in names:
            s.add_argument(n)
        return s
    add("start", cmd_start, "list")
    for name, fn in (("finish", cmd_finish), ("unfinished", cmd_unfinished)):
        s = add(name, fn, "list", "session")
        s.add_argument("--covered", required=True)
        s.add_argument("--doubts", default="")
        s.add_argument("--hard", default="")
        if name == "unfinished":
            s.add_argument("--left", required=True)
            s.add_argument("--resume", required=True)
    add("understood", cmd_understood, "list", "concept")
    s = add("mark", cmd_mark, "question")
    s.add_argument("level", choices=list(AGAIN))
    s.add_argument("--topic")
    add("save", cmd_save, "message")
    a = p.parse_args()
    if a.cmd != "save":
        who(a.learner)
    a.fn(a)


if __name__ == "__main__":
    main()
