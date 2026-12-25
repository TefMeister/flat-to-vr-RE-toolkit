"""Menu-o-matiC / Move-o-matiC: the replay engine both tools share.

Runs a route's steps in order:
    {"launch": "..."}                      start the game, then wait for its window
    {"sleep": 2.0}                         wait
    {"key": "enter"}                       tap a key
    {"click": [x, y]}                      left-click at a point (fractions of the window)
    {"wheel": N, "at": [x, y]}             turn the mouse wheel N notches (negative = down) at a point
    {"hold": ["w", "a"], "seconds": 1.5}   hold keys together (walk, drive, steer)          (Move-o-matiC)
    {"turn": [dx, dy]}                     move the mouse by dx, dy (turn the camera)        (Move-o-matiC)
    {"play": [[dt, key, 1|0], ...]}        replay what a person played, with its exact timing (setup mode)
    {"wait": "<checkpoint>"}               wait until a small patch of the window looks like the saved one
    {"pad": "a"} / {"pad": "stick 0 1 2"}  the kept pretend Xbox pad (Backstage, PROTOCOL 51): a button, a stick held
                                           X Y for SECONDS, "rstick", "lt", "rt"
With the extra `backstage` on (and no "backstage": false in the route) the launch starts the watcher that keeps the
game's windows off the screen (the route's "exe", plus a launch step's "also_watch": ["ModOrganizer.exe"]), and a
route with pad steps gets the pad plugged in before the game starts.
While waiting it checks that the game is still open and answering, so a crash or a hang is told apart from a
slow screen. Output: one JSON line per event.
"""
import json
import os
import re
import sys
import ctypes
import time

import mom_route as R
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import hidden  # noqa: E402  the one way Lanes starts a program: never a black window (0.125.1)

# ---- Settings ----------------------------------------------------------------
POLL_S = 0.5                 # how often a wait re-checks its checkpoint
DEFAULT_WAIT_TIMEOUT_S = 90  # loading screens can be long
WINDOW_TIMEOUT_S = 240       # after a launch step
LAUNCH_SETTLE_S = 2.0        # after the window appears, before the first key
PAD_SETTLE_S = 0.25          # after a pad command's own time: the keeper reads its file every 0.05 s
GAME_GONE_WAIT_S = 60        # a launch waits this long for the last copy of the route's "exe" to close (2026-11-10)
HUNG_GIVE_UP_S = 60          # 'Not Responding' this long in a row = give up (games do hang briefly while loading)
FROZEN_S = 30                # a timeout with the picture unchanged this long is reported as "frozen"
EXIT_LOST, EXIT_GONE, EXIT_HUNG, EXIT_ASK = 2, 3, 4, 5
# F-629: starting one of the person's own Steam games by its number is what a route is for; anything else a route wants
# started (a program, a script, another Steam order, a web address) is shown and asked once on each PC
STEAM_GAME = re.compile(r"steam://(?:rungameid|run|launch)/\d+/?", re.I)
ALLOWED = os.path.join(os.environ.get("LANES_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "lanes"),
                       "menu-o-matic-starts.json")


def say(**fields):
    """One JSON line per event, so another program (or an AI) can read the result reliably."""
    print(json.dumps(fields, ensure_ascii=False), flush=True)


def starts(route):
    """everything the route's launch steps would start, in order, each once"""
    return list(dict.fromkeys(str(s["launch"]).strip() for s in route["steps"] if "launch" in s))


def allowed():
    try:
        with open(ALLOWED, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def allow(route):
    """the person said yes to what this route starts (or made the route here): remembered on this PC only"""
    have = allowed()
    for s in starts(route):
        have.setdefault(s, time.strftime("%Y-%m-%d"))
    os.makedirs(os.path.dirname(ALLOWED), exist_ok=True)
    with open(ALLOWED, "w", encoding="utf-8") as f:
        json.dump(have, f, indent=1)


def not_allowed(route):
    have = allowed()
    return [s for s in starts(route) if not STEAM_GAME.fullmatch(s) and s not in have]


def lost_dir_of(a):
    """0.137.2 (F-473, 2026-12-17): where a lost step's pictures go. Given (--lost-dir): that folder. Not given: a fixed
    work folder in the Lanes state folder, never the folder Menu-o-matiC was started from (run from its own folder, the
    pictures landed inside the Lanes code clone and the close-out box said NOT SAVED)."""
    if getattr(a, "lost_dir", None):
        return a.lost_dir
    state = os.environ.get("LANES_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "lanes")
    return os.path.join(state, "menu-o-matic-lost")


def lost(route, index, step, hwnd, lost_dir, distance, reason):
    """Save what the screen showed (a full half-size picture and the checkpoint patch) and report."""
    import mom_window as W
    os.makedirs(lost_dir, exist_ok=True)
    img = W.capture(hwnd)
    full = os.path.join(lost_dir, "lost-full.png")
    patch = os.path.join(lost_dir, "lost-patch.png")
    img.resize((img.width // 2, img.height // 2)).save(full)
    R.crop(img, route["checkpoints"][step["wait"]]["region"]).save(patch)
    import state_o_matic                           # what does the game seem to be doing instead?
    guess, why, _ = state_o_matic.observe(hwnd, 1.5)
    say(event="lost", route=route["route"], step=index, checkpoint=step["wait"], reason=reason,
        distance=round(distance, 2), note=route["checkpoints"][step["wait"]].get("note", ""),
        state_guess=guess, state_why=why, full=full, patch=patch)
    sys.exit(EXIT_LOST)


def gone(index, what):
    """The game's window is gone (closed or crashed), or never came."""
    say(event="gone", step=index, reason=what)
    sys.exit(EXIT_GONE)


def wait_for(route, i, step, hwnd, timeout, lost_dir):
    """Poll one checkpoint until it matches or the step's time runs out, checking on every poll that the game
    is still there and still answering. Returns the last distance."""
    import mom_window as W
    now = time.time()
    end = now + (step.get("timeout") or timeout)
    # "repress": N = if the screen has not come after N seconds, repeat the last key tap OR key hold. A tap is
    # too short for some things: Burnout only shows its map once the car actually moves (2026-09-28).
    repress = step.get("repress")
    last_action = next((s for s in reversed(route["steps"][:i]) if "key" in s or "hold" in s or "play" in s),
                       None)
    next_press = now + repress if repress and last_action else None
    still, hung_since, d, unchanged = R.StillWatch(), None, 255.0, 0.0
    while time.time() < end:
        if not W.is_open(hwnd):
            hwnd = W.find_window(route["window"])     # some games swap their start-up window for the real one
            if not hwnd:
                gone(i, f"the game window closed while waiting for '{step['wait']}' (crashed or quit)")
        if W.is_hung(hwnd):
            hung_since = hung_since or time.time()
            if time.time() - hung_since >= HUNG_GIVE_UP_S:
                say(event="not_responding", step=i, seconds=int(time.time() - hung_since),
                    reason="Windows reports the game as Not Responding")
                sys.exit(EXIT_HUNG)
            time.sleep(POLL_S)
            continue
        hung_since = None
        try:
            img = W.capture(hwnd)
        except W.NotInFront:
            if not W.is_open(hwnd):
                gone(i, "the game window closed")
            raise
        except RuntimeError:                       # no picture yet: a window still starting up, or minimised
            time.sleep(POLL_S)                     # for a moment (Alice, 2026-09-29); keep waiting
            continue
        d, ok = R.matches(route, step["wait"], img)
        if ok:
            return d, hwnd
        unchanged = still.update(img, time.time())
        if next_press and time.time() >= next_press:
            if "key" in last_action:
                W.tap(last_action["key"], hwnd)
            elif "play" in last_action:
                import mom_record as C
                C.play(last_action["play"], hwnd)
            else:
                W.hold(last_action["hold"], last_action["seconds"], hwnd)
            say(event="repress", step=i, action=last_action)
            next_press = time.time() + repress
        time.sleep(POLL_S)
    if unchanged >= FROZEN_S:
        reason = f"frozen: the whole picture has not changed for {int(unchanged)} s"
    else:
        reason = "a different screen than expected (the picture is still moving)"
    lost(route, i, step, hwnd, lost_dir, d, reason)


def unexpected(route, index, step, img, lost_dir, readings):
    """An expect failed: the input is NOT sent. Keep the picture and say what was expected (mom_expect)."""
    os.makedirs(lost_dir, exist_ok=True)
    full = os.path.join(lost_dir, f"unexpected-step{index}.png")
    img.resize((max(1, img.width // 2), max(1, img.height // 2))).save(full)
    action = {k: step[k] for k in ("key", "click", "wheel", "hold", "turn") if k in step}
    say(event="unexpected", route=route["route"], step=index, would_send=action or "input", readings=readings,
        reason="the screen is not the one this step expects, so the input was NOT sent", full=full,
        note=step.get("note", ""))
    sys.exit(EXIT_LOST)


INPUTS = ("key", "click", "wheel", "hold", "turn", "play", "pad")


def run_route(route, start, timeout, lost_dir, check_mode="auto"):
    """runs the route; a game parked off the screen for its keys comes back however the run ends (an exit too)"""
    import mom_window as W
    parked = [None]
    try:
        _run_route(route, start, timeout, lost_dir, check_mode, parked)
    finally:
        unpark(W, parked)


def _run_route(route, start, timeout, lost_dir, check_mode, parked):
    import mom_window as W
    import mom_expect as E
    W.KEY_MODE = route.get("key_input", "sendinput")     # how this game takes keys (mom_window.KEY_MODE)
    W.EXE = route.get("exe") or W.EXE                    # the game's program, if the route names it
    # (a stand-in window module in the tests has no Backstage: then it is simply off)
    W.BACKSTAGE = bool(getattr(W, "_bs", None)) and route.get("backstage", True) is not False and W._bs().is_on()
    uses_pad = any("pad" in st for st in route["steps"])
    if W.BACKSTAGE:
        say(event="backstage", note="the game runs off the screen (extra `backstage`); flash log: backstage.py report")
    E.validate(route, route.get("route", "route"))
    # the picture checks before key presses (mom_expect): only routes that have any, and only on the runs they are due
    expecting = any(E.tests_of(s) for s in route["steps"])
    prev = E.run_began(route) if expecting else None
    checks = None                                        # decided at the first step with an expect (window is up)
    hwnd = W.find_window(route["window"])
    for i, step in enumerate(route["steps"]):
        if i < start:
            continue
        if "launch" in step:
            if hwnd:
                say(event="skip", step=i, why="window already open")
                continue
            # a copy still closing from the last run has no window but is still there: never start a second one
            # beside it (2026-11-10, two FalloutNV.exe at once, neither answering a close). Needs the route's "exe".
            if W.EXE:
                end, pids = time.time() + GAME_GONE_WAIT_S, W.running(W.EXE)
                while pids and time.time() < end:
                    time.sleep(1.0)
                    pids = W.running(W.EXE)
                if pids:
                    gone(i, f"{W.EXE} is still running (process {', '.join(map(str, pids))}) with no window after "
                            f"{GAME_GONE_WAIT_S} s: close it first; a second copy was not started")
            if uses_pad:                                  # before the game: some games look for pads only at start
                W._bs().pad_start()
                time.sleep(W._bs().PAD_PLUG_S)
            if W.BACKSTAGE:
                names = [n for n in [W.EXE] + list(step.get("also_watch", [])) if n]
                if names:
                    _p, flash_log = W._bs().start_watch(names)
                    time.sleep(0.5)                       # its hooks are up before the game's first window
                    say(event="watching", programs=names, flash_log=flash_log)
                else:
                    say(event="backstage", note="the route names no \"exe\": nothing to keep off the screen")
            os.startfile(step["launch"]) if hasattr(os, "startfile") else hidden.Popen([step["launch"]])  # window-ok: starts the game itself
            # "wait_for": a window that appears BEFORE the game's own (a launcher dialog); the game window is
            # then looked up again at the next step
            hwnd = W.wait_window(step.get("wait_for") or route["window"], step.get("timeout") or WINDOW_TIMEOUT_S,
                                 exe="" if step.get("wait_for") else None)   # a launcher may be another program
            if not hwnd:
                try:   # 0.126.0 (issue #16): Steam may be waiting on a question in its own window
                    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                    import steam_check
                    held = steam_check.waiting()
                except Exception:  # noqa: BLE001 - the check is a help, never a new way to fail
                    held = None
                if held:
                    gone(i, steam_check.say(held))
                gone(i, f"no game window within {step.get('timeout') or WINDOW_TIMEOUT_S} s: it did not start, "
                        "or it crashed while starting")
            time.sleep(LAUNCH_SETTLE_S)
            if step.get("wait_for"):
                hwnd = None
            say(event="launched", step=i)
            continue
        if "sleep" in step:
            time.sleep(step["sleep"])
            continue
        if "close" in step:                            # ask the window to close (WM_CLOSE), for games whose own
            target = hwnd or W.find_window(route["window"])   # exit is exactly that (Manhunt); never a kill
            if target:
                ctypes.windll.user32.SendMessageTimeoutW(target, 0x0010, 0, 0, 2, 5000, None)
            end = time.time() + (step.get("timeout") or 30)
            while time.time() < end and target and W.is_open(target):
                time.sleep(0.5)
            say(event="closed", step=i, still_open=bool(target and W.is_open(target)))
            if uses_pad and not (target and W.is_open(target)):
                W._bs().pad_send(["quit"])               # the game is gone: the pad comes out
            continue
        if "pad" in step:
            words = str(step["pad"]).split()
            W._bs().pad_send(words)
            hold_s = float(words[3]) if words[0] in ("stick", "rstick") and len(words) > 3 else W._bs().TAP_S
            time.sleep(hold_s + PAD_SETTLE_S)
            say(event="pad", step=i, sent=step["pad"])
            continue
        if "button" in step:                           # a launcher dialog's button, pressed with BM_CLICK
            end = time.time() + (step.get("timeout") or WINDOW_TIMEOUT_S)
            while not W.click_button(step["dialog"], step["button"]):
                if time.time() > end:
                    gone(i, f"no '{step['button']}' button in a window titled like '{step['dialog']}'")
                time.sleep(1.0)
            say(event="button", step=i, button=step["button"])
            hwnd = W.wait_window(route["window"], step.get("timeout") or WINDOW_TIMEOUT_S)
            if not hwnd:
                gone(i, "the game window did not appear after the button")
            continue
        if "picture" in step:                          # the route's RESULT: e.g. the key bindings page
            os.makedirs(lost_dir, exist_ok=True)
            out = os.path.join(lost_dir, f"{route['route']}-{step['picture']}.png")
            W.capture(hwnd or W.find_window(route["window"])).save(out)
            say(event="picture", step=i, name=step["picture"], out=out,
                note="read it once and keep what it says in the route (note), so it is not looked at again")
            continue
        if not hwnd:
            hwnd = W.wait_window(route["window"], WINDOW_TIMEOUT_S)
        if not hwnd or not W.is_open(hwnd):
            gone(i, "the game window is not there")
        if E.tests_of(step) and any(k in step for k in INPUTS):
            if checks is None:
                size, prog = W.client_size(hwnd), W.program_path(hwnd)
                checks, why = E.due(route, size, prog, check_mode, prev)
                E.checks_decided(route, size, prog, checks)
                say(event="checks", due=checks, why=why)
            if E.step_checked(step, checks, check_mode):
                ok, readings, img = E.check_step(route, step, lambda: W.capture(hwnd))
                if not ok:
                    unexpected(route, i, step, img, lost_dir, readings)
                say(event="expected", step=i, read=[r["read"] for r in readings])
        if W.BACKSTAGE and hwnd and not parked[0] and any(k in step for k in ("key", "hold", "play"))                 and route.get("park_while_driving", True) is not False:
            # 0.130.0: with the game BEHIND your windows, your own pointer passing over it hovered its menus and moved
            # the selection, so a key landed on the wrong row (Hard Reset, 2026-11-28). While a route presses keys the
            # game is parked off the screen; it comes back where it was when the route ends.
            try:
                bs = W._bs()
                if bs.place() == bs.BEHIND and bs.move_away(hwnd):
                    parked[0] = hwnd
                    say(event="backstage", note="the game is parked off the screen while the route presses keys")
            except Exception:  # noqa: BLE001 - parking is a help, never a new way to fail
                pass
        if "key" in step:
            W.tap(step["key"], hwnd)
            say(event="key", step=i, key=step["key"])
        elif "click" in step:
            W.click(hwnd, *step["click"])
            say(event="click", step=i, at=step["click"])
        elif "wheel" in step:
            W.wheel(hwnd, step["wheel"], *step.get("at", [0.5, 0.5]))
            say(event="wheel", step=i, clicks=step["wheel"], at=step.get("at", [0.5, 0.5]))
        elif "hold" in step:
            W.hold(step["hold"], step["seconds"], hwnd)
            say(event="hold", step=i, keys=step["hold"], seconds=step["seconds"])
        elif "turn" in step:
            W.turn(hwnd, *step["turn"])
            say(event="turn", step=i, by=step["turn"])
        elif "play" in step:
            import mom_record as C
            C.play(step["play"], hwnd)
            say(event="play", step=i, events=len(step["play"]))
        elif "todo" in step:
            say(event="skip", step=i, why="a marker that is not a checkpoint yet (mark-image turns it into one)")
        elif "wait" in step:
            d, hwnd = wait_for(route, i, step, hwnd, timeout, lost_dir)
            say(event="reached", step=i, checkpoint=step["wait"], distance=round(d, 2))
    if expecting:
        E.run_finished(route)
    say(event="done", route=route["route"])


def unpark(W, parked):
    if parked[0]:
        try:
            W._bs().bring_back(parked[0])
        except Exception:  # noqa: BLE001
            pass
        parked[0] = None


def cmd_run(a):
    """Run one or more route files in a row (a menu route, then a movement route). --from applies to the first."""
    for path in a.routes:                                 # all of them before the first one starts
        new = not_allowed(R.load(path))
        if new:
            say(event="ask", route=path, would_start=new,
                note="this route starts something this PC has not been asked about, and routes come from other people "
                     "too. Nothing was started. Show the person exactly what it would start and ask; on their yes: "
                     "menu_o_matic.py allow <route>, then run it again")
            sys.exit(EXIT_ASK)
    mode = "force" if getattr(a, "check", False) else "off" if getattr(a, "no_check", False) else "auto"
    for n, path in enumerate(a.routes):
        run_route(R.load(path), a.start if n == 0 else 0, a.timeout, lost_dir_of(a), mode)
