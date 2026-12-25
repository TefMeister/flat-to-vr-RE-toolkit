"""Menu-o-matiC - drive a game's menus by recorded routes, and record new routes cheaply.

For any person or AI that can run a command and (only when needed) look at a picture. Windows only.

    look   <window> OUT.png [--region x,y,w,h] [--scale 0.5]   save what the window shows (all or a patch)
    windowcheck <window> [--route FILE] [--confirmed]          windowed or fullscreen? Measures the window AND
                                                               the screen; ASK the person ONCE per game, then
                                                               --confirmed stores their yes in the route
    press  <window> KEY [--route FILE] [--changed OUT.png]     press a key; optionally record it, and save
                                                               a crop of only what the key changed
    click  <window> x,y [--route FILE]                         left-click a point (fractions of the window);
                                                               optionally record it
    wheel  <window> N [--at x,y] [--route FILE]                turn the mouse wheel N notches (negative = down) with
                                                               the cursor at a point (default the middle)
    mark   <window> FILE NAME --region x,y,w,h [--note ..]     save a checkpoint (and a step that waits for it)
    check  <window> FILE NAME                                  does the screen match that checkpoint now?
    new    FILE --game G --window W --route R [--from S --to S]   start an empty route file; --from/--to name
                                                               where it starts and ends (closed, gameplay,
                                                               keybindings...), so a game's routes form a MAP
    add    FILE (--sleep S | --launch URL | --picture NAME | --button TEXT --dialog TITLE)
                                                               add a plain step; --picture saves what the
                                                               screen shows (a key bindings page); --button
                                                               presses a launcher dialog's button (BM_CLICK)
    A route's "key_input" says how the game takes keys: "sendinput" (default), "post" (window messages, for
    games SendInput never reaches) or "both".
    routes FOLDER                                              the map: every route of a game, start -> end
    share                                                      may routes and KNOWN.md go to GitHub from here?
                                                               only from the person's own repo (exit 0 = yes)
    known  FOLDER [--add SECTION "TEXT"]                       what the game has taught us (KNOWN.md beside the
                                                               routes): read it before every launch; add what
                                                               you learn the same session (mom_known.py)
    SETUP, done once per game WITH the person (see README.md, "Setting a game up"):
    record <window> FILE [--frames DIR]                        the person plays: Home = start (may be before
                                                               the game starts), Page Down + a key = one step
                                                               (a picture of the screen + that key), End = stop.
                                                               Nothing else is recorded; if it goes wrong, redo it
    mark-image FILE N NAME --region x,y,w,h [--image PNG]      marker N (or any saved picture) -> checkpoint
    probe  <window> KEYS [--seconds S] [--region ..] [--watch-file LOG]   does this key reach the game?
    note   FILE "TEXT"                                         keep what the person said (controls, save slot)
    brief  FILE [--why ..] [--start ..] [--move .. (repeat)] [--screen ..] [--avoid ..] [--end ..]
                                                               what the TEST needs to see happen on screen;
                                                               with no options, prints it. `record` prints it
                                                               first, so the person knows exactly what to play
    run    FILE [FILE ..] [--from N] [--lost-dir DIR] [--timeout S]  replay one or more routes in a row;
                                                               stops at the first checkpoint that does not match

<window> is a part of the window's title ("=TITLE" for the exact title), or the program alone ("FalloutNV.exe").
Every command also takes --exe PROGRAM (or the route file's "exe"): then a window of any other program is refused,
however well its title matches (2026-11-10: a chat thread called "Fallout 3/NV VR" was taken for the game).

Regions are fractions of the window (x,y,width,height), so a route recorded in one window size replays in
another. Exit codes: 0 done; 2 lost (the checkpoint never matched: the JSON says whether the picture was
frozen or just different); 3 the game window closed, crashed or never opened; 4 Windows reported the game
'Not Responding' for a minute; 1 anything else. A wait keeps trying for its whole time limit (default 90 s,
`--timeout`, or `"timeout"` on the step), so a slow loading screen is fine.

HOW TO SPEND LITTLE (the point of the tool; see README.md):
  1. `look --scale 0.5` ONCE to see the screen (a half-size picture costs a quarter of a full one).
  2. `press <window> down --changed crop.png`: the tool itself finds what changed - normally the menu lines -
     and saves only that patch. Read the small crop, not the screen.
  3. Keep reading crops of that region. Take a full picture again only when a crop stops making sense.
  4. `mark` each screen as you reach it. Next time, `run` replays everything with no pictures at all.
"""
import argparse
import re
import json
import os
import sys
import time

import mom_route as R
from mom_run import DEFAULT_WAIT_TIMEOUT_S, cmd_run, say

# ---- Settings ----------------------------------------------------------------
KEY_SETTLE_S = 0.8           # after a key, before a "what changed" capture
NOISE_GAP_S = 0.8            # between the two no-key captures that find self-moving parts


def need_window(title):
    import mom_window as W
    hwnd = W.find_window(title)
    if not hwnd:
        say(event="error", error=W.missing(title))
        sys.exit(1)
    if not W.focus(hwnd):
        say(event="error", error="the window could not be brought to the front; nothing was sent")
        sys.exit(1)
    return hwnd


def window_verdict(hwnd):
    """Is the game in a real window, or fullscreen? Measures the window AND the screen: a game told only a
    size can switch the whole display to that size (Prototype, 2026-09-29), so the window alone lies."""
    import ctypes
    import ctypes.wintypes as wt
    u = ctypes.windll.user32
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    win = (r.right - r.left, r.bottom - r.top)
    screen = (u.GetSystemMetrics(0), u.GetSystemMetrics(1))
    covers = r.left <= 0 and r.top <= 0 and win[0] >= screen[0] and win[1] >= screen[1]
    return dict(window=list(win), client=list(__import__("mom_window").client_size(hwnd)), screen=list(screen),
                verdict="FULLSCREEN (the window covers the whole screen)" if covers else "windowed",
                ask_the_person="Is the game window the right size? Ask only when the window is new or changed, and do "
                               "not wait for the answer. Never ask whether they can see the session: once the "
                               "game is windowed, they place the windows themselves.")


def cmd_windowcheck(a):
    """Windowed or fullscreen? The person confirms ONCE per game (--confirmed stores it in the route); after
    that the check only measures, and asks again only if the window no longer matches what was confirmed."""
    import datetime
    import mom_window as W
    hwnd = W.find_window(a.window)
    if not hwnd:
        say(event="error", error=W.missing(a.window))
        sys.exit(1)
    v = window_verdict(hwnd)
    route = R.load(a.route) if a.route else None
    ok = route.get("window_confirmed") if route else None
    if a.confirmed:
        if not route:
            say(event="error", error="--confirmed needs --route (the confirmation is kept in the route file)")
            sys.exit(1)
        route["window_confirmed"] = {"date": datetime.date.today().isoformat(), "window": v["window"]}
        R.save(route, a.route)
        v.pop("ask_the_person")
        v["confirmed"] = "stored: this game will not ask again while the window stays this size"
    elif ok and v["verdict"] == "windowed" and ok.get("window") == v["window"]:
        v.pop("ask_the_person")
        v["confirmed"] = f"the person confirmed this window on {ok['date']}; no need to ask"
    hint = W.scaling_hint(hwnd)
    if hint:
        v["windows_scaling"] = hint
    say(event="windowcheck", **v)


def sheet(images, labels, cols=None, bright=False):
    """0.119.0: several small looks tiled into ONE labelled picture (Developer PC, RE4 2026-11-19: a hand-made sheet
    cut the pictures read by about four in five). bright=True lifts dark scenes so they can be read."""
    from PIL import Image, ImageDraw, ImageOps
    n = len(images)
    cols = cols or min(n, 3)
    rows = (n + cols - 1) // cols
    tw, th = images[0].size
    band = 18
    out = Image.new("RGB", (cols * tw, rows * (th + band)), (24, 24, 24))
    d = ImageDraw.Draw(out)
    for i, (im, label) in enumerate(zip(images, labels)):
        if bright:
            im = ImageOps.autocontrast(im, cutoff=1)
        x, y = (i % cols) * tw, (i // cols) * (th + band)
        out.paste(im.resize((tw, th)), (x, y + band))
        d.text((x + 4, y + 3), label, fill=(255, 220, 90))
    return out


def cmd_look(a):
    import mom_window as W
    if a.sheet and a.sheet > 1:
        hwnd = need_window(a.window)
        shots, labels, t0 = [], [], time.time()
        for k in range(a.sheet):
            im = W.capture(hwnd)
            if a.region:
                im = R.crop(im, R.parse_region(a.region))
            shots.append(im.resize((max(1, int(im.width * a.scale)), max(1, int(im.height * a.scale)))))
            labels.append("%d  +%.1f s" % (k + 1, time.time() - t0))
            if k < a.sheet - 1:
                time.sleep(a.every)
        img = sheet(shots, labels, bright=a.bright)
        img.save(a.out)
        say(event="look", out=a.out, size=list(img.size), looks=a.sheet)
        return
    img = W.capture(need_window(a.window))
    if a.region:
        img = R.crop(img, R.parse_region(a.region))
    if a.scale != 1.0:
        img = img.resize((max(1, int(img.width * a.scale)), max(1, int(img.height * a.scale))))
    img.save(a.out)
    say(event="look", out=a.out, size=list(img.size))


def cmd_press(a):
    import mom_window as W
    hwnd = need_window(a.window)
    noise = before = None
    if a.changed:
        noise = W.capture(hwnd)          # two captures with no key between them: whatever differs
        time.sleep(NOISE_GAP_S)          # moves by itself and is left out of "what changed"
        before = W.capture(hwnd)
    try:
        W.tap(a.key, hwnd)
    except KeyError:
        say(event="error", error=f"unknown key {a.key!r}", known=sorted(W.KEYS))
        sys.exit(1)
    if a.route:
        route = R.load(a.route)
        route["steps"].append({"key": a.key.lower()})
        R.save(route, a.route)
    result = {"event": "press", "key": a.key}
    if a.changed:
        time.sleep(KEY_SETTLE_S)
        after = W.capture(hwnd)
        regions = R.changed_regions(before, after, noise)
        if regions:
            R.crop(after, regions[0]).save(a.changed)
            result.update(changed_region=",".join(str(v) for v in regions[0]), crop=a.changed,
                          other_regions=[",".join(str(v) for v in r) for r in regions[1:4]])
        else:
            result.update(changed_region=None, note="nothing on screen changed")
    say(**result)


def cmd_click(a):
    import mom_window as W
    hwnd = need_window(a.window)
    point = R.parse_point(a.point)
    W.click(hwnd, *point)
    if a.route:
        route = R.load(a.route)
        route["steps"].append({"click": point})
        R.save(route, a.route)
    say(event="click", at=point)


def cmd_wheel(a):
    import mom_window as W
    hwnd = need_window(a.window)
    at = R.parse_point(a.at) if a.at else (0.5, 0.5)
    W.wheel(hwnd, a.clicks, *at)
    if a.route:
        route = R.load(a.route)
        route["steps"].append({"wheel": a.clicks, "at": list(at)})
        R.save(route, a.route)
    say(event="wheel", clicks=a.clicks, at=list(at))


def cmd_mark(a):
    import mom_window as W
    img = W.capture(need_window(a.window))
    region = R.parse_region(a.region)
    route = R.load(a.route)
    if a.name in route["checkpoints"]:
        say(event="error", error=f"checkpoint {a.name!r} already exists in {a.route}")
        sys.exit(1)
    R.add_checkpoint(route, a.name, region, R.signature(R.crop(img, region)), a.note, a.tol, a.spot_tol)
    R.save(route, a.route)
    say(event="mark", checkpoint=a.name, region=a.region)


def cmd_check(a):
    import mom_window as W
    img = W.capture(need_window(a.window))
    d, ok = R.matches(R.load(a.route), a.name, img)
    say(event="check", checkpoint=a.name, distance=round(d, 2), match=ok)


def cmd_new(a):
    if os.path.exists(a.route):
        say(event="error", error=f"{a.route} already exists")
        sys.exit(1)
    route = R.new_route(a.game, a.window, a.name, exe=a.exe or "")
    route["from"], route["to"] = a.start_state, a.end_state      # a MAP of the game: routes join end to start
    R.save(route, a.route)
    say(event="new", route=a.route, start=a.start_state, end=a.end_state)


def cmd_add(a):
    route = R.load(a.route)
    if a.sleep is not None:
        route["steps"].append({"sleep": a.sleep})
    elif a.picture:
        route["steps"].append({"picture": a.picture})       # the route's result is a picture (a settings page)
    elif a.button:
        route["steps"].append({"button": a.button, "dialog": a.dialog})   # a launcher's Play button
    elif a.key:
        import mom_window as W
        if a.key.lower() not in W.KEYS:
            say(event="error", error=f"unknown key '{a.key}'")
            sys.exit(2)
        route["steps"].append({"key": a.key.lower()})   # 0.119.0: a key step written without pressing it
    else:
        route["steps"].append({"launch": a.launch})
        import mom_run
        mom_run.allow({"steps": [{"launch": a.launch}]})    # made here, so it is this PC's own (F-629)
    R.save(route, a.route)
    say(event="add", step=route["steps"][-1])


def cmd_allow(a):
    """After the person's yes: what this route starts may be started on this PC from now on (F-629)."""
    import mom_run
    route = R.load(a.route)
    mom_run.allow(route)
    say(event="allowed", route=a.route, starts=mom_run.starts(route))


def cmd_record(a):
    """Setup mode, the player's scheme (2026-09-29): Home starts, Page Down + a key records one step, End stops.
    The window does not have to exist yet: Home may be pressed before the game starts."""
    import mom_steps as C
    route = R.load(a.route)
    frames_dir = a.frames or os.path.splitext(a.route)[0] + "-frames"
    print_brief(route)                      # what the person should play, before they start
    hwnd = __import__("mom_window").find_window(a.window)
    if hwnd and not route.get("window_confirmed"):
        say(event="window", **window_verdict(hwnd))  # confirm with the person before recording
    say(event="recording", start="Home = start (may be before the game starts); while the game is open these keys count only in its window",
        step="Page Down, then the key that gets past this screen", stop="End = stop", pictures=frames_dir)
    steps, final = C.record_steps(a.window, frames_dir)
    route["steps"].extend(C.to_route_steps(steps, final))
    R.save(route, a.route)
    say(event="recorded", steps=len(steps), keys=[s["key"] for s in steps], end_picture=bool(final),
        note="pictures stay on this PC; never commit them. Next: mark-image each marker, or start again")

def cmd_mark_image(a):
    """Turn marker N (a saved picture) into a checkpoint: a region of that picture."""
    from PIL import Image
    route = R.load(a.route)
    todos = [i for i, s in enumerate(route["steps"]) if "todo" in s]
    if a.n >= len(todos):
        say(event="error", error=f"there are only {len(todos)} unfinished markers")
        sys.exit(1)
    i = todos[a.n]
    region = R.parse_region(a.region)
    img = Image.open(a.image or route["steps"][i]["todo"])
    route["checkpoints"][a.name] = {"region": region, "sig": R.signature(R.crop(img, region)), "tol": a.tol,
                                    "spot_tol": a.spot_tol, "note": a.note}
    kind = route["steps"][i].get("kind", "key")
    route["checkpoints"][a.name]["state"] = "menu" if kind == "key" else "loading"   # State-o-matiC can use it
    route["steps"][i] = {"wait": a.name}
    R.save(route, a.route)
    say(event="mark", checkpoint=a.name, from_marker=a.n)


def cmd_probe(a):
    """Does this key reach the game? Holds it and reports what changed in a region, and in a log file."""
    import mom_window as W
    hwnd = need_window(a.window)
    region = R.parse_region(a.region) if a.region else [0.0, 0.0, 1.0, 1.0]
    size = os.path.getsize(a.watch_file) if a.watch_file and os.path.exists(a.watch_file) else None
    before = R.crop(W.capture(hwnd), region)
    W.hold([k.strip() for k in a.keys.split(",")], a.seconds, hwnd)
    after = R.crop(W.capture(hwnd), region)
    d = R.distance(R.signature(before), R.signature(after))
    result = dict(event="probe", keys=a.keys, region_changed=d > R.STILL_DIFFERENCE, difference=round(d, 2))
    if size is not None:
        with open(a.watch_file, "rb") as f:
            f.seek(size)
            new = f.read().decode("utf-8", "replace").splitlines()
        result.update(new_log_lines=len(new), last_log_lines=new[-3:])
    if a.out:
        after.save(a.out)
        result.update(picture=a.out)
    say(**result)


BRIEF_FIELDS = (                 # the order a brief is printed in, and what each line is called
    ("why", "What the test is for"),
    ("start", "Start from"),
    ("move", "Then do this"),
    ("screen", "Keep this on screen"),
    ("avoid", "Avoid"),
    ("end", "End like this"),
)


def print_brief(route):
    """The person-readable sheet: exactly what has to happen on screen for the test to gather its data."""
    brief = route.get("brief")
    if not brief:
        return False
    print(f"=== TEST BRIEF: {route.get('route', '')} ===", flush=True)
    for key, label in BRIEF_FIELDS:
        value = brief.get(key)
        if not value:
            continue
        if isinstance(value, list):
            print(f"{label}:", flush=True)
            for n, line in enumerate(value, 1):
                print(f"  {n}. {line}", flush=True)
        else:
            print(f"{label}: {value}", flush=True)
    print("=" * 40, flush=True)
    return True


def cmd_brief(a):
    """Write (or, with no options, print) what the test needs to see happen on screen."""
    route = R.load(a.route)
    brief = route.setdefault("brief", {})
    changed = False
    for key, _ in BRIEF_FIELDS:
        value = getattr(a, key)
        if value:
            brief[key] = value
            changed = True
    if changed:
        R.save(route, a.route)
    if not print_brief(route):
        say(event="error", error="this route has no brief yet: add one with --why, --start, --move ...")
        sys.exit(1)
    say(event="brief", route=a.route, saved=changed)


def cmd_routes(a):
    """The map of one game: every route in its folder, where it starts and where it ends, so routes can be
    chained (closed -> gameplay, then gameplay -> key bindings)."""
    import glob
    rows = []
    for path in sorted(glob.glob(os.path.join(a.folder, "*.json"))):
        try:
            r = R.load(path)
        except Exception:
            continue
        rows.append(dict(route=os.path.basename(path), start=r.get("from", "?"), end=r.get("to", "?"),
                         steps=len(r.get("steps", [])), checkpoints=len(r.get("checkpoints", {})),
                         what=(r.get("brief") or {}).get("why", ""),
                         window_confirmed=(r.get("window_confirmed") or {}).get("date")))
    say(event="routes", folder=a.folder, routes=rows)


def cmd_share(a):
    """0.135.7 (F-023, F-142): say whether routes and KNOWN.md may be committed and pushed from this PC"""
    import mom_known as K
    ok, why = K.share()
    print(("SHARE: " if ok else "KEEP LOCAL: ") + why, flush=True)
    sys.exit(0 if ok else 1)


def cmd_known(a):
    """Print what this game has taught us and its route map, or add one dated line to it."""
    import mom_known as K
    try:
        a.folder = K.resolve(a.folder)
        before = K.ensure(a.folder) if a.add else ""
        if a.add:
            after = K.add(a.folder, a.add[0], a.add[1])
    except ValueError as e:
        say(event="error", error=str(e))
        sys.exit(1)
    if a.add:
        # 0.130.0: say what was added, and only that (the whole file and the route list read as "nothing added",
        # so a second try doubled the lines, Prototype 2026-12-05)
        new_lines = [l for l in after.split("\n") if l not in before.split("\n")]
        print(("ADDED under %s: %s" % (K.match_section(a.add[0]), new_lines[-1])) if new_lines
              else "ALREADY THERE: the same line is in that section; nothing added", flush=True)
        ok, why = K.share()
        say(event="known", folder=a.folder, file=K.path_of(a.folder), added=bool(new_lines), share=ok, save=why)
        return
    print(K.ensure(a.folder), flush=True)
    say(event="known", folder=a.folder, file=K.path_of(a.folder), added=False)
    cmd_routes(a)


def cmd_note(a):
    route = R.load(a.route)
    route.setdefault("setup_notes", []).append(a.text)
    R.save(route, a.route)
    say(event="note", notes=len(route["setup_notes"]))


def cmd_expect(a):
    """Give step N (a key, click, wheel or hold) a picture check that runs before its input (mom_expect)."""
    import mom_expect as E
    route = R.load(a.route)
    if not 0 <= a.step < len(route["steps"]) or not any(k in route["steps"][a.step] for k in
                                                         ("key", "click", "wheel", "hold", "turn", "play")):
        say(event="error", error=f"step {a.step} is not a key, click, wheel or hold step")
        sys.exit(1)
    test = {"test": a.test}
    if a.test == "checkpoint":
        test["name"] = a.name
    else:
        if not a.region:
            say(event="error", error="--region x,y,w,h is needed for a number test"); sys.exit(1)
        test["region"] = R.parse_region(a.region)
    read = None
    if a.image and a.test != "checkpoint":
        from PIL import Image
        read = round(E.measure(Image.open(a.image), test), 3)
        if a.min is None and a.max is None:      # a limit between this picture and an empty screen
            test.update(E.suggest_limit(a.test, read))
    if a.min is not None:
        test["min"] = a.min
    if a.max is not None:
        test["max"] = a.max
    step = route["steps"][a.step]
    step["expect"] = E.tests_of(step) + [test] if a.alt else test
    if a.always:
        step["always"] = True
    E.validate(route, a.route)
    R.save(route, a.route)
    say(event="expect", step=a.step, test=test, read_on_image=read, ways=len(E.tests_of(step)),
        always=bool(step.get("always")))


def register_common(sub):
    """The commands both Menu-o-matiC and Move-o-matiC have."""
    s = sub.add_parser("look"); s.add_argument("window"); s.add_argument("out")
    s.add_argument("--region"); s.add_argument("--scale", type=float, default=1.0)
    s.add_argument("--sheet", type=int, default=0, help="N looks tiled into one labelled picture (0.119.0)")
    s.add_argument("--every", type=float, default=1.0, help="seconds between the looks of a sheet")
    s.add_argument("--bright", action="store_true", help="lift dark scenes in a sheet so they can be read")
    s.set_defaults(f=cmd_look)
    s = sub.add_parser("press"); s.add_argument("window"); s.add_argument("key")
    s.add_argument("--route"); s.add_argument("--changed"); s.set_defaults(f=cmd_press)
    s = sub.add_parser("click"); s.add_argument("window"); s.add_argument("point")
    s.add_argument("--route"); s.set_defaults(f=cmd_click)
    s = sub.add_parser("wheel"); s.add_argument("window"); s.add_argument("clicks", type=int)
    s.add_argument("--at"); s.add_argument("--route"); s.set_defaults(f=cmd_wheel)
    s = sub.add_parser("mark"); s.add_argument("window"); s.add_argument("route"); s.add_argument("name")
    s.add_argument("--region", required=True); s.add_argument("--note", default="")
    s.add_argument("--tol", type=float, default=R.DEFAULT_TOLERANCE)
    s.add_argument("--spot-tol", type=float, default=R.DEFAULT_SPOT_TOLERANCE); s.set_defaults(f=cmd_mark)
    s = sub.add_parser("check"); s.add_argument("window"); s.add_argument("route"); s.add_argument("name")
    s.set_defaults(f=cmd_check)
    s = sub.add_parser("new"); s.add_argument("route"); s.add_argument("--game", required=True)
    s.add_argument("--window", required=True); s.add_argument("--route", dest="name", required=True)
    s.add_argument("--from", dest="start_state", default="closed", help="where it starts, e.g. closed, gameplay")
    s.add_argument("--to", dest="end_state", default="gameplay", help="where it ends, e.g. gameplay, keybindings")
    s.set_defaults(f=cmd_new)
    s = sub.add_parser("add"); s.add_argument("route"); g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--sleep", type=float); g.add_argument("--launch"); g.add_argument("--picture")
    g.add_argument("--button"); g.add_argument("--key"); s.add_argument("--dialog", default="")
    s.set_defaults(f=cmd_add)
    s = sub.add_parser("routes"); s.add_argument("folder"); s.set_defaults(f=cmd_routes)
    s = sub.add_parser("share")   # 0.135.7 (F-023): may routes and KNOWN.md go to GitHub from here? exit 0 = yes
    s.set_defaults(f=cmd_share)
    s = sub.add_parser("known"); s.add_argument("folder"); s.add_argument("--add", nargs=2, metavar=("SECTION", "TEXT"))
    s.set_defaults(f=cmd_known)
    s = sub.add_parser("record"); s.add_argument("window"); s.add_argument("route"); s.add_argument("--frames")
    s.set_defaults(f=cmd_record)
    s = sub.add_parser("mark-image"); s.add_argument("route"); s.add_argument("n", type=int); s.add_argument("name")
    s.add_argument("--region", required=True); s.add_argument("--image"); s.add_argument("--note", default="")
    s.add_argument("--tol", type=float, default=R.DEFAULT_TOLERANCE)
    s.add_argument("--spot-tol", type=float, default=R.DEFAULT_SPOT_TOLERANCE); s.set_defaults(f=cmd_mark_image)
    s = sub.add_parser("probe"); s.add_argument("window"); s.add_argument("keys")
    s.add_argument("--seconds", type=float, default=1.0); s.add_argument("--region"); s.add_argument("--watch-file")
    s.add_argument("--out"); s.set_defaults(f=cmd_probe)
    s = sub.add_parser("note"); s.add_argument("route"); s.add_argument("text"); s.set_defaults(f=cmd_note)
    s = sub.add_parser("windowcheck"); s.add_argument("window"); s.add_argument("--route")
    s.add_argument("--confirmed", action="store_true"); s.set_defaults(f=cmd_windowcheck)
    s = sub.add_parser("brief"); s.add_argument("route")
    s.add_argument("--why"); s.add_argument("--start"); s.add_argument("--move", action="append")
    s.add_argument("--screen"); s.add_argument("--avoid"); s.add_argument("--end"); s.set_defaults(f=cmd_brief)
    s = sub.add_parser("allow"); s.add_argument("route"); s.set_defaults(f=cmd_allow)
    s = sub.add_parser("run"); s.add_argument("routes", nargs="+")
    s.add_argument("--from", dest="start", type=int, default=0)
    s.add_argument("--lost-dir", default=None, help="where a lost step's pictures go (default: the Lanes state folder's menu-o-matic-lost, F-473)")
    s.add_argument("--timeout", type=float, default=DEFAULT_WAIT_TIMEOUT_S)
    g = s.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="look at every expect on this run")
    g.add_argument("--no-check", action="store_true", help="look at none, not even the 'always' ones")
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("expect"); s.add_argument("route"); s.add_argument("step", type=int)
    s.add_argument("--test", required=True, choices=("red", "bright", "dark", "checkpoint"))
    s.add_argument("--region"); s.add_argument("--name", help="the checkpoint, for --test checkpoint")
    s.add_argument("--min", type=float); s.add_argument("--max", type=float)
    s.add_argument("--image", help="a picture of the right screen: reads the number and suggests the limit")
    s.add_argument("--or", dest="alt", action="store_true", help="add as another way the screen may look")
    s.add_argument("--always", action="store_true", help="check on every run (New Game, overwrite save)")
    s.set_defaults(f=cmd_expect)


# The commands that press keys, click or turn: two of these from different sessions on one PC press into each
# other's game. Inside the Lanes plugin, the clash guard (../clash.py) holds "menu" while one runs; elsewhere (the
# toolkit copy) there is no guard and the command just runs.
PRESSING = ("press", "click", "wheel", "record", "probe", "run", "hold", "turn")


def keys_held(cmd):
    import contextlib
    guard = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clash.py")
    if cmd not in PRESSING or not os.path.isfile(guard):
        return contextlib.nullcontext()
    try:
        sys.path.insert(0, os.path.dirname(guard))
        import clash
        return clash.hold("menu")
    except Exception:
        return contextlib.nullcontext()


def add_exe_option(sub):
    """--exe PROGRAM on every command (2026-11-10): only that program's windows are taken."""
    for s in sub.choices.values():
        s.add_argument("--exe", default=None,
                       help="the game's program, e.g. FalloutNV.exe: a window of any other program is refused")


def set_exe(a):
    """The program to hold windows to: --exe, else the "exe" of the route file the command names (if any)."""
    import mom_window as W
    exe = getattr(a, "exe", None)
    if not exe:
        for name in ("route", "routes", "file", "states"):
            v = getattr(a, name, None)
            for path in (v if isinstance(v, list) else [v]):
                if isinstance(path, str) and path.endswith(".json") and os.path.isfile(path):
                    try:
                        exe = json.load(open(path, encoding="utf-8")).get("exe") or ""
                    except (OSError, ValueError):
                        exe = ""
                    if exe:
                        break
            if exe:
                break
    W.EXE = exe or ""


def safe_console():
    """2026-11-12, Developer PC: `known --add` wrote its line, then crashed printing the answer (UnicodeEncodeError on
    the console's old code page), so a retry wrote the line twice. What a console cannot show is printed as ?; the
    encoding stays the same, so programs that read our output decode it as before."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main(doc=__doc__, extra=None):
    safe_console()
    p = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    register_common(sub)
    if extra:
        extra(sub)
    add_exe_option(sub)
    # 0.135.1 (F-096): "turn WINDOW -300,0" (a turn to the left) was taken for an option and 154 turns failed quietly in
    # the RE4 play loop; a number pair with a minus in front is a value, on the top parser and every command's own
    signed = re.compile(r"^-\d+(?:\.\d+)?(?:,-?\d+(?:\.\d+)?)*$")
    p._negative_number_matcher = signed
    for sp in sub.choices.values():
        sp._negative_number_matcher = signed
    a = p.parse_args()
    import mom_window as W
    set_exe(a)
    try:
        with keys_held(a.cmd):
            a.f(a)
    except W.NotInFront as e:
        say(event="error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
