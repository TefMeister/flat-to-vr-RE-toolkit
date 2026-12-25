"""Offline tests for Menu-o-matiC's route logic: no window, no game. Run: python test_menu_o_matic.py"""
import os
import sys
import tempfile

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mom_route as R  # noqa: E402

FAILS = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def menu(highlight, size=(1280, 720)):
    """A fake menu: four text-like bars, one of them highlighted, on a noisy-ish background."""
    img = Image.new("RGB", size, (30, 30, 40))
    d = ImageDraw.Draw(img)
    for i in range(4):
        top = 300 + i * 60
        colour = (230, 180, 40) if i == highlight else (120, 120, 120)
        d.rectangle([400, top, 880, top + 40], fill=colour)
        d.text((420, top + 12), f"CHOICE {i}", fill=(0, 0, 0))
    return img


# Regions
check("parse_region accepts fractions", R.parse_region("0.1,0.2,0.3,0.4") == [0.1, 0.2, 0.3, 0.4])
for bad in ("1,2,3", "0.5,0.5,0,0.1", "-0.1,0,0.5,0.5", "0,0,1.5,0.2"):
    try:
        R.parse_region(bad)
        check(f"parse_region rejects {bad!r}", False)
    except ValueError:
        check(f"parse_region rejects {bad!r}", True)
check("region_pixels scales with the window", R.region_pixels([0.25, 0.5, 0.5, 0.25], (1280, 720)) == (320, 360, 960, 540)
      and R.region_pixels([0.25, 0.5, 0.5, 0.25], (2560, 1440)) == (640, 720, 1920, 1080))

# Signatures
a, b = menu(0), menu(1)
region = [0.3, 0.4, 0.4, 0.35]
sa, sb = R.signature(R.crop(a, region)), R.signature(R.crop(b, region))
check("signature has SIG_SIZE^2 values", len(sa) == R.SIG_SIZE ** 2)
check("same screen -> distance 0", R.distance(sa, R.signature(R.crop(menu(0), region))) == 0)
check("different highlight -> over the tolerance", R.distance(sa, sb) > R.DEFAULT_TOLERANCE)
big = menu(0).resize((2560, 1440))  # the same screen drawn in a bigger window
check("same screen at double size still matches",
      R.distance(sa, R.signature(R.crop(big, region))) <= R.DEFAULT_TOLERANCE)

def status(text):
    img = Image.new("RGB", (400, 120), (240, 240, 240))
    ImageDraw.Draw(img).text((300, 100), text, fill=(0, 0, 0))
    return img


tiny = [0.72, 0.8, 0.2, 0.15]
s2 = R.signature(R.crop(status("Ln 1, Col 2"), tiny))
s3 = R.signature(R.crop(status("Ln 1, Col 3"), tiny))
check("one changed digit: the mean alone would call it the same", R.distance(s2, s3) <= R.DEFAULT_TOLERANCE)
check("one changed digit: the spot check tells them apart", R.spot_distance(s2, s3) > R.DEFAULT_SPOT_TOLERANCE)

# Changed region: moving the highlight from line 0 to line 1 changes exactly those two bars
cr = R.changed_region(a, b)
check("changed_region finds a change", cr is not None)
if cr:
    left, top, right, bottom = R.region_pixels(cr, a.size)
    check("changed box covers both bars", left <= 400 and right >= 880 and top <= 300 and bottom >= 400)
    check("changed box leaves the other bars out", bottom < 420 + 20 + 0.02 * 720 + 1)
check("no change -> None", R.changed_region(a, menu(0)) is None)


def with_corner(img, colour):
    """The same screen with a small 'status' box in the bottom-right corner, like Notepad's Ln/Col."""
    img = img.copy()
    ImageDraw.Draw(img).rectangle([1150, 690, 1270, 715], fill=colour)
    return img


two = R.changed_regions(with_corner(a, (30, 30, 40)), with_corner(b, (250, 250, 250)))
check("two separate changes -> two patches", len(two) == 2)
check("biggest patch first (the menu, not the corner)", R.region_pixels(two[0], a.size)[1] < 400)
# A self-moving corner (animated background): it changes between the two no-key captures too.
noise_before, before = with_corner(a, (250, 250, 250)), with_corner(a, (200, 0, 0))
after = with_corner(b, (0, 200, 0))
only = R.changed_regions(before, after, noise_before)
check("self-moving part is ignored", len(only) == 1 and R.region_pixels(only[0], a.size)[1] < 400)

# Still pictures (frozen game) and click points
w_ = R.StillWatch()
check("a new picture starts the still clock at 0", w_.update(a, 100.0) == 0)
check("the same picture keeps the clock running", w_.update(menu(0), 130.0) == 30.0)
check("a changed picture resets it", w_.update(b, 131.0) == 0)
check("parse_point accepts fractions", R.parse_point("0.5,0.62") == [0.5, 0.62])
try:
    R.parse_point("600,400")
    check("parse_point rejects pixels", False)
except ValueError:
    check("parse_point rejects pixels", True)

# Recording: raw key events -> route steps
import mom_record as C  # noqa: E402
ev = [(0.5, "key", "w", True), (0.6, "key", "w", True), (2.0, "key", "d", True), (2.5, "key", "d", False),
      (3.0, "marker", "wait", True), (3.4, "key", "enter", True), (3.5, "key", "enter", False)]
st = C.build_steps(ev, {0: "frames/00.png"})
check("recording: auto-repeat downs are dropped", sum(1 for e in st[0]["play"] if e[1] == "w" and e[2] == 1) == 1)
check("recording: a key still held at a marker is released there", st[0]["play"][-1] == [0.0, "w", 0])
check("recording: the marker becomes a todo with its picture and kind", st[1] == {"todo": "frames/00.png", "at": 3.0, "kind": "wait"})
check("recording: the first key after a marker keeps its real delay", st[2]["play"][0] == [0.4, "enter", 1])
check("recording: holds keep their length", st[0]["play"][2] == [0.5, "d", 0])

# State-o-matiC: the judge
import random  # noqa: E402
import mom_state as S  # noqa: E402


def scene(seed, bars=False, spinner_at=None):
    rnd = random.Random(seed)
    img = Image.new("RGB", (640, 360), (90, 110, 130))
    d = ImageDraw.Draw(img)
    for _ in range(60):
        x, y = rnd.randrange(640), rnd.randrange(360)
        d.rectangle([x, y, x + 40, y + 30], fill=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)))
    if bars:
        d.rectangle([0, 0, 640, 45], fill=(0, 0, 0))
        d.rectangle([0, 315, 640, 360], fill=(0, 0, 0))
    return img


def still_with_spinner(k):
    img = Image.new("RGB", (640, 360), (20, 20, 25))
    ImageDraw.Draw(img).text((250, 150), "LOADING", fill=(200, 200, 200))
    ImageDraw.Draw(img).rectangle([560 + (k % 4) * 8, 300, 568 + (k % 4) * 8, 308], fill=(255, 255, 255))
    return img


check("letterbox: bars are seen", S.letterbox(scene(1, bars=True)))
check("letterbox: an ordinary picture has none", not S.letterbox(scene(1)))
busy = [scene(k) for k in range(5)]
avg, ever = S.motion(busy)
check("motion: a busy scene moves a lot", avg >= S.MOVING_SHARE)
spin = [still_with_spinner(k) for k in range(5)]
avg_s, ever_s = S.motion(spin)
check("motion: a spinner moves only a small patch", 0 < avg_s and ever_s <= S.SPINNER_MAX_SHARE)
check("motion: a still picture does not move", S.motion([menu(0), menu(0), menu(0)])[0] == 0)
base = {"letterbox": False, "motion": avg, "motion_anywhere": ever}
check("judge: taught screens win", S.judge(dict(base, taught="main_menu"))[0] == "main_menu")
check("judge: bars mean cutscene", S.judge(dict(base, letterbox=True, motion=0.3))[0] == "cutscene")
check("judge: moving and answering a key = gameplay", S.judge(dict(base, poke_answer=0.2))[0] == "gameplay")
check("judge: moving but not answering = cutscene", S.judge(dict(base, poke_answer=0.0))[0] == "cutscene")
# 2026-11-02, RE2: frozen at its loading text: every pixel still, no disk, 2.0 cores busy, Windows still "responding"
still = dict(base, motion=0.0, motion_anywhere=0.0, disk_mb_s=0.0)
# 2026-11-04, Village: an idle player in gameplay reads exactly the same (still, no disk, 3.8 cores) and the window answers;
# so without a poke it is "still" (idle or frozen), and a poke that changes nothing makes it "frozen"
check("judge: still, no disk, cores burning, no poke = still (idle or frozen)",
      S.judge(dict(still, cpu_cores=2.0, in_front=True, hung=False))[0] == "still")
check("judge: still, no disk, cores burning, a poke changes nothing = frozen",
      S.judge(dict(still, cpu_cores=2.0, in_front=True, hung=False, poke_answer=0.0))[0] == "frozen")
check("judge: Windows says not answering = frozen", S.judge(dict(still, hung=True))[0] == "frozen")
check("judge: the game's own Windows box = dialog, with its text (0.127.0)",
      S.judge(dict(still, dialog={"title": "Error", "text": ".NET assemblies not found"})) ==
      ("dialog", "the game shows a Windows box 'Error': .NET assemblies not found"))
check("judge: still and not in front = paused", S.judge(dict(still, cpu_cores=0.1, in_front=False, hung=False))[0] == "paused")
check("judge: still, in front, quiet = still", S.judge(dict(still, cpu_cores=0.4, in_front=True, hung=False))[0] == "still")
check("judge: a spinner keeps it from frozen", S.judge(dict(still, motion=0.004, motion_anywhere=0.02, cpu_cores=2.0, in_front=True))[0] != "frozen")
check("judge: moving, no poke = 'moving'", S.judge(base)[0] == "moving")
spin_signs = {"letterbox": False, "motion": avg_s, "motion_anywhere": ever_s}
check("judge: spinner alone = menu or loading screen", S.judge(spin_signs)[0] == "menu or loading screen")
check("judge: spinner + disk reads = loading", S.judge(dict(spin_signs, disk_mb_s=50))[0] == "loading")
check("judge: a still picture that answers a key = gameplay", S.judge({"letterbox": False, "motion": 0.0, "motion_anywhere": 0.0, "poke_answer": 0.2})[0] == "gameplay")
check("judge: nothing moves = still", S.judge({"letterbox": False, "motion": 0.0, "motion_anywhere": 0.0})[0] == "still")

# Route files
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "routes", "test.json")
    route = R.new_route("Test Game", "Test Window", "boot_to_menu")
    route["steps"].append({"key": "enter"})
    R.add_checkpoint(route, "menu_line0", region, sa, note="line 0 highlighted")
    R.save(route, path)
    back = R.load(path)
    check("route round-trips", back == route)
    check("matches: right screen", R.matches(back, "menu_line0", a)[1])
    check("matches: wrong screen", not R.matches(back, "menu_line0", b)[1])
    back["steps"].append({"wait": "nope"})
    R.save(back, path)
    try:
        R.load(path)
        check("load rejects a wait for an unknown checkpoint", False)
    except ValueError:
        check("load rejects a wait for an unknown checkpoint", True)

# KNOWN.md: what a game has taught us
import datetime
import mom_known as K
# 2026-11-10: a bare game name goes under the routes folder, never into the current folder
_keep = (os.environ.get("LANES_ROUTES"), os.environ.get("LANES_CONFIG"), os.getcwd())
with tempfile.TemporaryDirectory() as rt, tempfile.TemporaryDirectory() as here:
    os.chdir(here)
    os.environ["LANES_ROUTES"] = os.path.join(rt, "routes")
    check("known: a bare name goes under the routes folder", K.resolve("some-game") == os.path.join(rt, "routes", "some-game"))
    K.add(K.resolve("some-game"), "Hazards", "a test line")
    check("known: --add with a bare name writes into the routes folder",
          os.path.isfile(os.path.join(rt, "routes", "some-game", "KNOWN.md")) and not os.path.exists("some-game"))
    check("known: a path is used as given", K.resolve(os.path.join(here, "x")) == os.path.join(here, "x"))
    os.environ.pop("LANES_ROUTES")
    os.environ["LANES_CONFIG"] = os.path.join(here, "none.conf")       # no routes folder known
    try:
        K.resolve("some-game")
        check("known: a bare name with no routes folder is refused", False)
    except ValueError:
        check("known: a bare name with no routes folder is refused", not os.path.exists("some-game"))
    os.makedirs("old-game")
    open(os.path.join("old-game", "KNOWN.md"), "w").close()
    check("known: ...unless it already is a route folder here", K.resolve("old-game") == "old-game")
    # F-121 (Run 5, 2026-11-06): three Ashes launches ran the STOCK engine with none of our files and passed for a mod
    # test; every KNOWN.md now starts with a Launch part saying which build and files a launch loads, and how to tell
    t = K.template("Some Game")
    check("known: a new KNOWN.md starts with a Launch part (which build, which of our files, the log line that shows it)",
          "## Launch" in t and t.index("## Launch") < t.index("## Menus") and "log line" in t)
    body = K.add("old-game", "Launch", "our build logs a version ending in -m")
    check("known: --add Launch works on an older KNOWN.md without that part", "## Launch" in body and "-m" in body)
    # 0.135.7 (F-023, F-142): routes and KNOWN.md go to GitHub only from the person's own repo
    import subprocess as _sp
    _sp.run(["git", "init", "-q", os.path.join(here, "prof")], capture_output=True)
    _sp.run(["git", "-C", os.path.join(here, "prof"), "remote", "add", "origin",
             "https://github.com/SomeoneElse/ai-game-control-profiles.git"], capture_output=True)
    os.environ["LANES_GH_USER"] = "Newcomer"
    ok, why = K.share(os.path.join(here, "prof"))
    check("share: a copy of someone else's repo keeps routes on this PC", not ok and "SomeoneElse" in why)
    os.environ["LANES_GH_USER"] = "someoneelse"
    check("share: the person's own repo may be pushed", K.share(os.path.join(here, "prof"))[0])
    check("share: a plain folder keeps routes on this PC", not K.share(here)[0])
    os.environ.pop("LANES_GH_USER")
    # 0.135.2 (F-029): `routes =` naming a side root's copy (<root>-gu) gives way to the clone root's copy
    for r in ("gb", "gb-gu"):
        os.makedirs(os.path.join(here, r, "profiles", "routes"))
    with open(os.path.join(here, "side.conf"), "w", encoding="utf-8") as fh:
        fh.write("root = %s\nroutes = %s\n" % (os.path.join(here, "gb"), os.path.join(here, "gb-gu", "profiles", "routes")))
    os.environ["LANES_CONFIG"] = os.path.join(here, "side.conf")
    check("known: a routes folder in a side root gives way to the clone root's copy",
          os.path.normpath(K.routes_root()) == os.path.normpath(os.path.join(here, "gb", "profiles", "routes")))
    os.chdir(_keep[2])
for _k, _v in zip(("LANES_ROUTES", "LANES_CONFIG"), _keep[:2]):
    os.environ.pop(_k, None) if _v is None else os.environ.__setitem__(_k, _v)
with tempfile.TemporaryDirectory() as tmp:
    folder = os.path.join(tmp, "routes", "some-game")
    body = K.ensure(folder)
    check("known: made from the template, every section there", all(f"## {x}" in body for x in K.SECTIONS))
    day = datetime.date(2026, 10, 14)
    K.add(folder, "menus", "title screen: Enter, not Space", today=day)
    out = K.add(folder, "Menus", "options: third line", today=day)
    lines = out.split("\n")
    i = lines.index("## Menus")
    check("known: lines land under their section, in order",
          lines[i + 2] == "- 2026-10-14: title screen: Enter, not Space"
          and lines[i + 3] == "- 2026-10-14: options: third line")
    check("known: the next section still follows", "## Controls" in lines[i + 4:i + 6])
    try:
        K.add(folder, "Recipes", "x")
        check("known: an unknown section is refused", False)
    except ValueError:
        check("known: an unknown section is refused", True)

# 2026-11-12, Developer PC: `known --add` wrote its line, then crashed printing the answer on a console with an old
# code page, so a retry wrote it twice. The answer now prints with ? for what the console cannot show.
import subprocess as _sp
import tempfile as _tf
_d = _tf.mkdtemp()
_g = os.path.join(_d, "g")
os.makedirs(_g)
_env = dict(os.environ, PYTHONIOENCODING="cp1252")
_r = _sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "menu_o_matic.py"), "known", _g,
              "--add", "Tool ideas", "arrow \u2192 test \u2705"], capture_output=True, env=_env)
check("known --add on an old-code-page console finishes without a crash", _r.returncode == 0
      and b"UnicodeEncodeError" not in _r.stderr)
check("known --add on an old-code-page console writes its line once",
      open(os.path.join(_g, "KNOWN.md"), encoding="utf-8").read().count("arrow \u2192 test") == 1)

# 0.119.0: a game that streams from disk during play is not "loading" (Resident Evil 4, Developer PC 2026-11-19)
import mom_state as _S
_re4 = {"motion": 0.05, "motion_anywhere": 0.4, "letterbox": False, "disk_mb_s": 175.0, "cpu_cores": 4.0,
        "in_front": True}
check("RE4's 175 MB/s with the default line still reads as loading (the fault)", _S.judge(dict(_re4))[0] == "loading")
check("with RE4's own disk_loading_mb_s the same signs are not loading",
      _S.judge(dict(_re4, disk_loading_mb_s=400.0))[0] != "loading")
check("a picture that answers a key is gameplay whatever the disk reads",
      _S.judge(dict(_re4, poke_answer=0.3))[0] == "gameplay")
check("a real load (still picture, hard reads, no answer) is still loading",
      _S.judge(dict(_re4, motion=0.01, disk_mb_s=600.0, disk_loading_mb_s=400.0, poke_answer=0.0))[0] == "loading")

# 0.119.0: each tool sees real pixels at any display scaling (Developer PC at 200 %, 2026-11-19 / 20)
_here = os.path.dirname(os.path.abspath(__file__))
# F-090: frames are timed only while the game is in play, never on a paused or still picture
import state_o_matic as SOM
check("measure: gameplay may be timed", SOM.ok_to_measure("gameplay")[0])
check("measure: a still picture may not (a paused game looks still)", not SOM.ok_to_measure("still")[0])
check("measure: a pause menu or box may not", not SOM.ok_to_measure("dialog")[0] and not SOM.ok_to_measure("menu or loading screen")[0])
check("measure: the game's log saying paused wins over a moving picture",
      not SOM.ok_to_measure("moving", {"paused": True})[0])
# F-120 (2026-11-06): in VR the desktop window can stand still while the headset gets every frame; a frozen or still
# verdict first asks for a heartbeat log the game's states.json names
with tempfile.TemporaryDirectory() as _hd:
    _hb = os.path.join(_hd, "heartbeat.log")
    open(_hb, "w").write("alive: 15.2 ms avg\n")
    alive, why = SOM.vr_alive({"alive_log": _hb})
    check("vr: a fresh heartbeat log named in states.json means alive", alive and "heartbeat" in why)
    os.utime(_hb, (1, 1))
    check("vr: an old heartbeat log does not", not SOM.vr_alive({"alive_log": _hb})[0])
    check("vr: no heartbeat named: no sign", not SOM.vr_alive({})[0])
    # F-508 (0.138.1): the desktop window does not even answer Windows, and the game runs on in the headset
    import mom_window as _W
    _was = _W.hung, SOM.game_dialog
    _W.hung, SOM.game_dialog = (lambda h: True), (lambda h: None)
    try:
        os.utime(_hb, None)
        _st, _why, _sg = SOM.observe(0, 1, {"alive_log": _hb, "checkpoints": {}})
        check("vr: a window that does not answer with a fresh heartbeat is vr, not frozen", _st == "vr" and "headset" not in _st
              and _sg.get("vr_alive"))
        os.utime(_hb, (1, 1))
        check("... and with an old heartbeat it is frozen", SOM.observe(0, 1, {"alive_log": _hb, "checkpoints": {}})[0] == "frozen")
    finally:
        _W.hung, SOM.game_dialog = _was
for _tool in ("menu_o_matic.py", "state_o_matic.py", "move_o_matic.py"):
    _code = ("import sys, runpy\nsys.argv = ['x', '--help']\nsys.path.insert(0, %r)\n"
             "try:\n    runpy.run_path(%r, run_name='__main__')\nexcept SystemExit:\n    pass\n"
             "import mom_window as W\nprint('AWARE', W.dpi_aware_now())") % (_here, os.path.join(_here, _tool))
    _r = _sp.run([sys.executable, "-c", _code], capture_output=True, text=True,
                        env={k: v for k, v in os.environ.items() if k != "__COMPAT_LAYER"})
    check(f"{_tool} is aware of display scaling with no __COMPAT_LAYER", "AWARE True" in _r.stdout)

# 2026-11-23: a frozen game's known cause, read from the loader's log beside it (State-o-matiC says why and what to do)
import time as _time  # noqa: E402
with tempfile.TemporaryDirectory() as _d:
    _log = os.path.join(_d, S.LOADER_LOG)
    check("frozen cause: no log beside the game = no known cause", S.frozen_cause(_d) is None)
    with open(_log, "w", encoding="utf-8") as _f:
        _f.write("[info] Locking loader lock...\n" + "[info] [Thread.cpp:42] Suspending 1\n" * 62 + "[info] [Thread.cpp:60] Resuming 1\n" * 17)
    _old = _time.time() + 120
    _c = S.frozen_cause(_d, now=_old)
    check("frozen cause: threads paused and never let go, the log still = the loader's start-up hang",
          _c is not None and _c["cause"] == "loader_startup_hang" and "62" in _c["why"] and "17" in _c["why"] and "start the game again" in _c["do"])
    check("frozen cause: the same log still being written is not called yet", S.frozen_cause(_d, now=_time.time()) is None)
    with open(_log, "w", encoding="utf-8") as _f:
        _f.write("[info] [Thread.cpp:42] Suspending 1\n" * 76 + "[info] [Thread.cpp:60] Resuming 1\n" * 76 + "textures have been setup\n")
    check("frozen cause: a good start (as many let go as paused, textures set up) = no known cause", S.frozen_cause(_d, now=_old) is None)

# 0.130.0: a VR mod's two eyes side by side with bars is not a cutscene; a real cinema frame still is
import random as _rnd  # noqa: E402
_rnd.seed(1)
_eye = Image.new("RGB", (400, 300), "black")
_dr = ImageDraw.Draw(_eye)
for _i in range(60):
    _x, _y = _rnd.randint(0, 380), _rnd.randint(0, 280)
    _dr.rectangle((_x, _y, _x + 20, _y + 20), fill=(_rnd.randint(40, 255),) * 3)
_sbs = Image.new("RGB", (800, 400), "black")
_sbs.paste(_eye, (0, 50))
_sbs.paste(_eye, (400, 50))
_cine = Image.new("RGB", (800, 400), "black")
_cine.paste(_eye.resize((800, 300)), (0, 50))
check("side by side: two eyes with bars are seen as a VR mirror", S.side_by_side(_sbs) and S.letterbox(_sbs))
check("side by side: a cinema frame is not", not S.side_by_side(_cine))
check("side by side: bars over two eyes are not called a cutscene",
      S.judge({"letterbox": True, "side_by_side": True, "motion": 0.3, "motion_anywhere": 0.5})[0] != "cutscene")
check("side by side: bars over a cinema frame still are",
      S.judge({"letterbox": True, "side_by_side": False, "motion": 0.3, "motion_anywhere": 0.5})[0] == "cutscene")

# 0.130.0: a dated text is dated once, a retry adds nothing, the number-pad dot key exists
import mom_known as _K  # noqa: E402
import mom_window as _W  # noqa: E402
with tempfile.TemporaryDirectory() as _kd:
    _K.ensure(_kd)
    _K.add(_kd, "Hazards", "2026-12-05: the marker key is numpad dot")
    _b = _K.add(_kd, "Hazards", "2026-12-05: the marker key is numpad dot")
    _hits = [l for l in _b.split("\n") if "numpad dot" in l]
    check("known --add: a text that starts with a date is dated once", len(_hits) == 1 and _hits[0].count("2026-12-05") == 1)
    check("known --add: the same line again is not added twice", len(_hits) == 1)
check("the number-pad dot key is in the key table",
      any(isinstance(v, dict) and "numpaddot" in v for v in vars(_W).values()))

# 0.135.1 (F-096): a turn to the left ("-300,0") is a value, not an option
import subprocess as _sp  # noqa: E402
# 0.135.7: a scratch state folder, so a game session running on this PC (its clash lock) does not answer instead
with tempfile.TemporaryDirectory() as _sd:
    _r = _sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "move_o_matic.py"), "turn",
                  "NoSuchWindowForTheTest", "-300,0"], capture_output=True, text=True,
                 env=dict(os.environ, LANES_STATE_DIR=_sd))
check("turn takes a negative number pair (a left turn) as its value",
      "no visible window" in (_r.stdout + _r.stderr) and "unrecognized" not in (_r.stdout + _r.stderr))

print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
