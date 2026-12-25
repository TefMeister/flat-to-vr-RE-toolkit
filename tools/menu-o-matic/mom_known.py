"""What a game has taught us: one KNOWN.md beside its routes, read before every launch, added to as we learn.

The routes say WHAT to press; KNOWN.md says what was learned getting there: each menu screen and the button that
gets past it, the controls that work (held or tapped, how long), the save spot, the hazards (walls, intro videos,
"keep these settings?" countdowns) and what failed. A session reads it before the game starts, so it already knows
how to reach gameplay, and adds every new thing the same session it learns it, so each run leaves the game easier
to drive than it found it.

    known FOLDER                       print KNOWN.md (made from the template if missing) and the route map

FOLDER is the game's routes folder, or just its name ("tale-of-two-wastelands"): a bare name is looked up in the
routes folder (LANES_ROUTES, else `routes =` in lanes.conf), never made in the current folder (2026-11-10: a bare
name put a stray game folder on the Desktop). With no routes folder known, a bare name that is not already a route
folder here is refused.
    known FOLDER --add SECTION "TEXT"  add one dated line under a section (Launch, Menus, Controls, Save spot, Hazards,
                                       What failed, Tool ideas)

Only game facts belong here: route folders are often shared publicly.
"""
import datetime
import re
import os
import sys

SECTIONS = ["Launch", "Menus", "Controls", "Save spot", "Hazards", "What failed", "Tool ideas"]
# F-121 (Run 5, 2026-11-06): three launches ran the STOCK engine with none of our files and passed for a mod test
LAUNCH_HINT = ("Which program build and which of our files a launch loads, and the log line that shows it "
               "(check it before believing a mod result).")
FILE_NAME = "KNOWN.md"


def template(game):
    lines = [f"# {game}: what we know about driving it", "",
             "Read before every launch. Add what you learn the same session (`known FOLDER --add ...`).",
             "Only game facts: no paths, machine names or people.", ""]
    for s in SECTIONS:
        lines += [f"## {s}", ""] + ([LAUNCH_HINT, ""] if s == "Launch" else [])
    return "\n".join(lines)


def conf_value(key):
    """`key =` in lanes.conf (LANES_CONFIG, ~/.claude, ~/.config/lanes)"""
    home = os.path.expanduser("~")
    confs = [os.environ["LANES_CONFIG"]] if os.environ.get("LANES_CONFIG") else \
        [os.path.join(home, ".claude", "lanes.conf"), os.path.join(home, ".config", "lanes", "lanes.conf")]
    for path in confs:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    k, sep, value = line.partition("=")
                    if sep and k.strip() == key and not line.lstrip().startswith("#"):
                        return value.split(" #")[0].strip().strip('"').strip("'")
        except OSError:
            pass
    return ""


def main_root_copy(path):
    """0.135.2 (F-029, 2026-11-24): `routes =` named the copy in the tool check's side root (<root>-gu), so an /lm
    session's `known --add` wrote its lessons into another lane's copy. When the routes folder sits in a side root
    <root>-xx and the clone root holds the same folder, the clone root's copy is the one used."""
    root = os.path.normpath(os.path.expanduser(conf_value("root"))) if conf_value("root") else ""
    full = os.path.normpath(os.path.expanduser(path))
    if not root:
        return path
    parent, stem = os.path.dirname(root), os.path.basename(root)
    rel = os.path.relpath(full, parent) if os.path.splitdrive(full)[0].lower() == os.path.splitdrive(parent)[0].lower() else ""
    first, _, rest = rel.replace("\\", "/").partition("/")
    if rest and first.startswith(stem + "-") and os.path.isdir(os.path.join(root, rest)):
        return os.path.join(root, rest)
    return path


def routes_root():
    """The routes folder: LANES_ROUTES, else `routes =` in lanes.conf (LANES_CONFIG, ~/.claude, ~/.config/lanes);
    a side root's copy gives way to the clone root's (main_root_copy)."""
    if os.environ.get("LANES_ROUTES"):
        return os.environ["LANES_ROUTES"]
    value = conf_value("routes")
    return main_root_copy(value) if value else ""


def repo_owner(folder):
    """the GitHub account a folder's clone belongs to (origin's owner), '' when it is no clone or not on GitHub"""
    import subprocess
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import hidden   # the one way Lanes starts a program: never a black window
    try:
        r = hidden.run(["git", "-C", folder, "remote", "get-url", "origin"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    m = re.search(r"github\.com[:/]+([^/]+)/", (r.stdout or "").strip()) if r.returncode == 0 else None
    return m.group(1) if m else ""


def me():
    """the GitHub account signed in on this PC (LANES_GH_USER for a test), '' when none"""
    if "LANES_GH_USER" in os.environ:
        return os.environ["LANES_GH_USER"]
    import subprocess
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import hidden
    try:
        r = hidden.run(["gh", "api", "user", "-q", ".login"], capture_output=True, text=True, timeout=30)
        return (r.stdout or "").strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def share(folder=""):
    """0.135.7 (F-023, F-142, F-009): may a saved route or KNOWN.md line go to GitHub? Only when the routes folder is a
    clone of the person's own repo. Tefa, 2026-12-10: a newcomer's routes and KNOWN.md go in their own repo if they
    choose to set one up, otherwise they stay on their PC only; never into someone else's repo (the Workshop's copy of
    Tefa's profiles repo held 9 commits it could never push, and its close-out box still said SAVED).
    (yes, why) - why is one plain line."""
    folder = folder or routes_root()
    if not folder or not os.path.isdir(folder):
        return False, "no routes folder: routes and KNOWN.md stay on this PC"
    owner, who = repo_owner(folder), me()
    if not owner:
        return False, "the routes folder is not a GitHub clone: routes and KNOWN.md stay on this PC (commit nothing)"
    if not who or owner.lower() != who.lower():
        return False, ("the routes folder is a copy of %s's repo, not yours: keep routes and KNOWN.md on this PC, "
                       "commit nothing there (set up your own repo for them if you want them on GitHub)" % owner)
    return True, "the routes folder is your own repo (%s): commit and push routes and KNOWN.md" % owner


def resolve(folder):
    """The folder KNOWN.md belongs in. A path (with a slash, absolute, or starting with '.') is used as given. A bare
    name goes under the routes folder; with none known, it is used only if it is already a route folder here (has
    KNOWN.md or a route file), else ValueError: a typo or a stray name never makes a new folder in the current one."""
    if os.path.isabs(folder) or "/" in folder or "\\" in folder or folder.startswith("."):
        return folder
    root = routes_root()
    if root:
        return os.path.join(root, folder)
    if os.path.isdir(folder) and any(n == FILE_NAME or n.endswith(".json") for n in os.listdir(folder)):
        return folder
    raise ValueError(f"{folder!r} is a bare game name and no routes folder is known: give the game's routes folder "
                     "itself, or set `routes =` in lanes.conf (LANES_ROUTES for one command)")


def path_of(folder):
    return os.path.join(folder, FILE_NAME)


def ensure(folder):
    """Return KNOWN.md's text, creating it from the template the first time."""
    p = path_of(folder)
    if not os.path.exists(p):
        os.makedirs(folder, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(template(os.path.basename(os.path.normpath(folder))))
    with open(p, encoding="utf-8") as f:
        return f.read()


def match_section(name):
    for s in SECTIONS:
        if s.lower() == name.strip().lower():
            return s
    raise ValueError(f"unknown section {name!r}; use one of: {', '.join(SECTIONS)}")


def add(folder, section, text, today=None):
    """Add '- YYYY-MM-DD: text' at the end of a section. Returns the new file text."""
    section = match_section(section)
    body = ensure(folder)
    stamp = (today or datetime.date.today()).isoformat()
    # 0.130.0: a text that already starts with a date ("2026-12-05: ...") is not dated twice (Prototype, 2026-12-05).
    # 0.131.0: and it keeps ITS date, not today's (the 0.130.0 test passed only on the day it was written)
    own = re.match(r"^\s*-?\s*(\d{4}-\d{2}-\d{2})\s*:\s*", text.strip())
    if own:
        stamp, text = own.group(1), text.strip()[own.end():]
    entry = f"- {stamp}: {text}"
    if entry in body.split("\n"):
        return body                     # the same line twice (a retry) is not added again
    lines = body.split("\n")
    head = f"## {section}"
    if head not in lines:
        lines += ["", head, ""]
    i = lines.index(head) + 1
    end = i
    while end < len(lines) and not lines[end].startswith("## "):
        end += 1
    last = end
    while last > i and lines[last - 1].strip() == "":
        last -= 1
    lines[last:last] = [entry] if last > i else ["", entry]
    out = "\n".join(lines)
    with open(path_of(folder), "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    return out
