# The Toolkit — tested tools, by job

Every tool below has been used on at least one of our real conversions. For each:
**what it is**, **why we reach for it**, the **[PLAYBOOK.md](PLAYBOOK.md) phase** it
serves, and **which of our games proved it**. If a tool isn't here, we haven't
personally relied on it yet — this list is deliberately "battle-tested only".

Full attribution and links are in [`CREDITS.md`](CREDITS.md).

---

## Turnkey VR frameworks (use these when the engine matches)

Always check for existing prior art *for the engine family* before doing manual work.
When one of these fits, it collapses Phases 1 and 5–6 into configuration.

### REFramework — praydog
- **Link:** https://github.com/praydog/REFramework · docs: https://cursey.github.io/reframework-book/ · https://refdocs.praydog.com/
- **What:** Mod loader, Lua/C++ scripting platform, and generic 6DOF VR for **all RE
  Engine games** (RE2/RE3/RE7/RE8/DMC5/MHR/…).
- **Why we use it:** For RE Engine titles it *is* the foothold — it already solves
  injection, the VR runtime, and per-eye rendering. Our RE2/RE3 work builds on top of
  it rather than reimplementing any of it. Its `RE8VR.cpp` / `FirstPerson.cpp` are the
  reference implementations for per-pass render flags and first-person joint handling.
- **Phase:** 1 (foothold), 5–6 (stereo + runtime), and the scripting API for polish.
- **Proven on:** RE2 / RE3 (arcade-controls-re2, RE3VRMODRELOADED work).
- **Docs:** the REFramework Book (Lua API) and refdocs.praydog.com (TDB/VM reference)
  — see `CREDITS.md`.

### UEVR — praydog
- **Link:** https://github.com/praydog/UEVR
- **What:** Unreal Engine VR injector, attaches to **UE 4.8 → 5.x** via Unreal's own
  reflection (RTTI/vtable scans for `FSceneView`, `GEngine`, the `UObject`/`FName`
  system).
- **Why we use it:** When the target *is* modern Unreal, it's turnkey. When it isn't
  (UE2/UE3 or non-Unreal), **it will not attach and cannot be made to** — but its
  **runtime + compositor + VR-math layers are the best open reference** for Phases 5–6
  (per-eye matrix construction, OpenXR/OpenVR submission, HMD pose, frame timing).
  Reuse that engine-agnostic half; ignore its Unreal-reflection camera plumbing.
- **Phase:** 5–6 as a reference implementation; direct use only on UE4.8+.
- **Proven on:** studied as reference for XIII (UE2) and Enslaved (UE3), where it
  cannot attach; see the PLAYBOOK appendix for the reuse/ignore split.

### uevr-mcp (UEVR-MCP) — elliotttate
- **Link:** https://github.com/elliotttate/uevr-mcp
- **What:** A UEVR plugin plus a connector that lets an AI assistant look inside a running Unreal Engine 4.22 to
  5.5 game: every object and function live, Lua run inside the game, the headset's and controllers' poses,
  screenshots, and hooks that log what the game calls.
- **Why we use it:** It answers questions about a running Unreal game in seconds that used to take a debugger
  session. The Lanes plugin installs it on a yes (`engine-mcp.py install uevr`).
- **Proven on:** Silent Hill 2 (2024 remake) with UEVR, in use since 2026-10. One thing to know (found
  2026-11-05): the 1.0.0 release rewrites a small file about six times a frame, which cost about 7 ms a frame
  there; the maker has fixed it on the main branch, so build from source or use a release newer than 1.0.0.

---

## Injection & hooking (Phase 1 foothold, Phase 3–4 overrides)

### Proxy-DLL injection (winmm.dll / dinput8.dll / version.dll)
- **What:** Our default zero-injector foothold — replace a system DLL the game loads,
  forward **every** export, run our code from `DllMain`/first export.
- **Why we use it:** Simplest reliable way to get our code in-process, and it loads
  *after* DRM unwrap so it targets the already-decrypted game. Pick a DLL with
  only-named exports that's trivially forwardable.
- **Phase:** 1. **Proven on:** the manual-engine projects (id Tech 5, Dunia, UE2/UE3
  targets).

### MinHook — TsudaKageyu & contributors
- **Link:** https://github.com/TsudaKageyu/minhook
- **What:** Minimalist x86/x64 function-hooking library (inline trampolines).
- **Why we use it:** The workhorse for hooking the graphics-API boundary
  (Present/swapchain, `OMSetRenderTargets`, device/context calls) and engine functions
  once we're in-process. Small, dependable, easy to vendor into the mod DLL.
- **Phase:** 1–4. **Proven on:** The Evil Within (id Tech 5) and the other manual
  targets.

---

## Debugger & automation (Phase 0 recon, Phase 3 model-building)

### x64dbg — mrexodia, Sigma, torusrxxx & the x64dbg community
- **Link:** https://github.com/x64dbg/x64dbg
- **What:** Open-source x64/x86 debugger for Windows.
- **Why we use it:** First read of the binary (renderer API, strings, console/cvar
  system), DRM/anti-debug recon, and stepping through camera/projection code to find
  where the world transform reaches the GPU.
- **Phase:** 0, 3–4. **Proven on:** all manual-engine projects.

### x64dbg-automate — dariushoule
- **Link:** https://github.com/dariushoule/x64dbg-automate · skills: https://github.com/dariushoule/x64dbg-skills
- **What:** Remote-automation plugin for x64dbg plus a Python client — script the
  debugger instead of clicking.
- **Why we use it:** Lets the *model* drive the debugger: set breakpoints, read memory,
  disassemble, dump state — repeatably and unattended. This is what makes the debugger
  part of the autonomous loop rather than a manual chore.
- **Phase:** 0, 3–4. **Proven on:** the manual-engine RE work.
- **Paired with:** the **x64dbg MCP server** and **x64dbg-skills** — see
  [`SKILLS.md`](SKILLS.md).

### Ghidrust — oofz
- **Link:** https://github.com/oofz/Ghidrust (Apache-2.0)
- **What:** A Rust reverse-engineering toolkit inspired by Ghidra (not a fork): loads PE/ELF,
  runs auto-analysis, lists strings/imports/cross-references, and **decompiles functions to
  pseudo-C**, from a CLI or an **MCP server** a session can call directly.
- **Why we use it:** It reads the game's *compiled* code with nothing running, which x64dbg cannot.
  On `re2.exe` it decompiled the aim-joint setup and joint-constraint functions, and showed that the
  support-hand joint is an *anchor* rather than the weapon-to-hand attach. That turned a dead end
  into a design decision. It was also used in the RE Village sky hunt.
- **Phase:** 0, 3. **Proven on:** RE2 (2026-09-05), RE Village.
- **Setup:** build from source with Rust (`cargo build --release`), then
  `claude mcp add --scope user ghidrust -- <path>/target/release/ghidrust.exe mcp`. See
  [`SETUP.md`](SETUP.md).
- ⚠️ **Do not debug-attach it to a running game.** On Silent Hill 2 (2026-11-05) `process_attach` in debug
  mode followed by `process_threads` froze the game for good, and `process_detach` did not let the threads
  run again; only stopping `ghidrust.exe` freed the game. `[verified-live 2026-11-05, n=1]` For "where is
  the game waiting" use [`waitstacks.py`](tools/waitstacks.py) instead; keep Ghidrust for reading files
  with nothing running.

---

## VR runtimes (Phase 6 — the North Star)

### OpenVR / SteamVR — Valve
- **Link:** https://github.com/ValveSoftware/openvr
- **What:** VR runtime + compositor. A Quest over a streaming link speaks SteamVR.
- **Why we use it:** The submission target for per-eye textures and the source of HMD
  pose. When we drive the compositor ourselves (non-REFramework engines), this is the
  runtime layer.
- **Phase:** 6. **Proven on:** the RE Engine path (via REFramework) and the target for
  manual conversions.

### OpenXR — The Khronos Group
- **Link:** https://www.khronos.org/openxr/ · SDK: https://github.com/KhronosGroup/OpenXR-SDK
- **What:** Cross-vendor VR runtime standard.
- **Why we use it:** The portable alternative to OpenVR for the runtime layer; UEVR's
  OpenXR path is our reference for how to do per-eye swapchain submission and pose
  sampling cleanly.
- **Phase:** 6. **Decision 2026-09-18:** OpenXR is now our **default output path** for new
  VR work. Reasons: the tooling around it is deeper, Virtual Desktop + Quest 3 is the
  household's actual setup, and OpenXR is what the desktop simulator below can stand in for.

### OpenXR-Simulator — elliotttate, extended by webhead2oo9
- **Link:** https://github.com/webhead2oo9/OpenXR-Simulator (the fork we use) ·
  original: https://github.com/elliotttate/OpenXR-Simulator
- **What:** A desktop OpenXR *runtime*. Any OpenXR application launched against it renders
  into a normal resizable window as a side-by-side stereo pair, with mouse/keyboard head
  control. MIT.
- **Why we use it:** It takes the headset out of the inner loop. The fork reproduces the
  measured per-eye FOV, panel resolution and IPD of ten headsets (Quest 2/3/Pro, Index,
  Vive Pro 2, Reverb G2, PS VR2, PICO 4, Bigscreen Beyond), so a projection error that only
  shows at one headset's FOV becomes reproducible at a desk. Frame timing is measured from
  real stereo `xrEndFrame` submissions, not window repaints, and `F3` gives rolling p50/p95.
  It ships a 32-bit runtime too, which several of our targets need.
- **How to use it without disturbing your headset setup:** set `XR_RUNTIME_JSON` for the one
  process, **not** the machine-wide runtime — `activate_simulator.ps1` changes the system
  default and has to be undone afterwards. Per-process leaves Virtual Desktop, SteamVR and
  Quest Link untouched.
- **It also ships an MCP server** (`mcp-server/`): per-eye screenshots, frame diagnostics,
  quad-layer flicker detection, `set_head_pose` / `set_fov` / `set_ipd` /
  `set_headset_profile`, `enable_pose_sweep`, `enable_anaglyph_preview` and `validate_stereo`.
  That is an agent-drivable stereo test rig — it answers the questions a session normally has
  to spend a human's eyes on.
- **The limit:** it is an OpenXR runtime. It does nothing for a mod that renders stereo itself
  into the game's own swapchain. It is a reason to choose OpenXR as the output path, not a
  free win for an existing custom-stereo mod.
- **Phase:** 6. **Proven on:** dev PC, 2026-09-18 — `tools/openxr-probe/` PASS, 30/30 frames,
  two stereo views, asymmetric mirrored FOV, 64.0 mm eye separation, p50 16.6 ms
  `[verified-live 2026-09-18, n=1]`.

---

## Engine-specific Lua toolkits (RE Engine polish, Phase 7)

### EMV-Engine — alphaZomega (alphazolam) · fork: EMV-Engine-SILVER (SilverEzredes)
- **Link:** https://github.com/alphazolam/EMV-Engine · fork: https://github.com/SilverEzredes/EMV-Engine-SILVER
- **What:** A large collection of REFramework Lua scripts (Enhanced Model Viewer,
  console, gravity gun, enemy spawner) and a shared utility library.
- **Why we use it:** A **technique reference** — e.g. a hook-timing technique from its
  live bone-posing tool was studied and reused (as technique, not copied code) for
  posture correction on the RE2 work. The SILVER fork is handy when upstream lags a
  game update.
- **Phase:** 7 (interaction/body polish on RE Engine). **Proven on:** RE2.

---

## Prior VR routes we mined as reference (not dependencies)

These are **closed-source, proprietary/commercial** products. They are not part of any
shipped mod and are listed only as *reference/inspiration* — we note that they exist and
what approach they take, drawn from **publicly available, non-paywalled** information.

> **Safety boundary (applies to everything in this section):** we use **none of their
> code**, decompile nothing, and reproduce **no paywalled or proprietary content** (paid
> builds, patron-only posts, internal docs). What we take is the publicly-known *concept*
> (e.g. "alternate-eye injection exists"), never their implementation. If any owner would
> rather not be referenced at all, we'll remove the mention — see [`CREDITS.md`](CREDITS.md).

### vorpX — Ralf Ostertag / Animation Labs
- **Link:** https://www.vorpx.com · forums: https://www.vorpx.com/forums/ (commercial
  product; **closed source, no public repository**)
- **What:** Commercial VR injection driver with per-game profiles.
- **Why noted:** For some of our targets (e.g. The Evil Within via a Z3D profile) it was
  the *only prior VR route in existence* — useful only to know "some VR path is possible"
  before doing it properly ourselves. We inspect none of its binaries and copy nothing.

### R.E.A.L. VR — Luke Ross
- **Links:** https://github.com/LukeRoss00/gta5-real-mod (the GTA V mod is
  source-**available** but **unlicensed** — all rights reserved by default: viewable, **not**
  reusable) · https://www.patreon.com/realvr. **Availability (verified Aug 2026):** the R.E.A.L.
  framework has been **free with optional donations since 15 March 2026** (formerly paid), after a
  CD Projekt DMCA over the paid Cyberpunk 2077 mod — **Cyberpunk 2077 is excluded** from the free
  release; the GTA V / RDR2 / Mafia mods were earlier pulled after a Take-Two complaint. See
  [Road to VR](https://roadtovr.com/luke-ross-vr-mods-free-cyberpunk-2077/).
- **What:** Alternate-eye (AER) D3D-injection VR mods for AAA games.
- **Why noted:** The *publicly-known concept* of alternate-eye injection is the
  inspiration. Because the GTA V repo carries **no license**, we treat its code as
  look-don't-touch and copy nothing from it; we likewise do not access, unpack, or reuse
  any donation-gated or previously-paid build. Only the idea, which is common knowledge, is
  ours to use.

---

## Making assets: pictures, 3D models, rigs and moves (Phase 7)

Free tools that run on our own graphics card (no sign-in, no credits, nothing refused), used first; the paid
service comes last, only for the step the free ones cannot do. The Lanes plugin installs the picture, 3D, voice and
sound makers as optional extras (0.136.0), with each one's makers, links and licence.

- **ComfyUI + FLUX.1 schnell: pictures from text.** https://github.com/Comfy-Org/ComfyUI (GPL-3.0, Comfy Org) and
  https://huggingface.co/black-forest-labs/FLUX.1-schnell (Apache-2.0, Black Forest Labs; what it makes may be used
  for anything). About 5 seconds a picture once loaded. **Proven on:** Ashes 2063: the reference pictures for the
  gas cylinders, pickups and props, each picked by Tefa and given an asset ID (2026-12-12 to 12-14). It ignores
  "no text", so fake lettering turns up on guns.
- **TRELLIS.2: a picture into a 3D model with colours.** https://github.com/microsoft/TRELLIS.2 (MIT, Microsoft);
  the Windows code and smaller model from https://github.com/visualbruno/ComfyUI-Trellis2, and GeForce 50-series
  builds of its parts from https://github.com/MakitaToki/trellis2-blackwell-wheels. About 2 minutes a model on a
  16 GB card. **Proven on:** Ashes 2063 props and pickups (picture, then TRELLIS.2, then cubes painted from the
  picture, 2026-12-13 onward). Honest limit: guns came out too dark and magazines bent, so guns still go through Meshy.
- **SkinTokens: bones and skin weights for a model, automatically.** https://github.com/VAST-AI-Research/SkinTokens
  (MIT, VAST-AI-Research and Tsinghua University; the successor of UniRig). About a minute a model. **Proven on:**
  the Ashes 2063 Pitfiend (a four-legged beast) and two human enemies, which then took a walk and recorded moves.
- **The CMU motion-capture library: recorded human moves.** https://mocap.cs.cmu.edu (2,548 moves, free to use in
  products; BVH conversion by Bruce Hahne). Our scripts put a move onto any human rig. **Proven on:** the Ashes 2063
  Outlaw (walk and punch) and Cannibal (walk). Our scripts and moves are in
  [free-mod-animations](https://github.com/TefMeister/free-mod-animations).
- **Meshy (paid, last): 3D models, texturing, rigging and moves.** https://www.meshy.ai, with its official Claude
  connector (see [`SKILLS.md`](SKILLS.md)). It refuses guns from text, and credits run out fast. **Proven on:** the
  starting models for the Ashes 2063, Hard Reset and Blood guns and the Demonic Donut Destruction models.
- Set up but **not yet proven on a real job** (2026-12-14): voices from text with Kokoro
  (https://github.com/hexgrad/kokoro, Apache-2.0) and Chatterbox (https://github.com/resemble-ai/chatterbox, MIT), and
  sound effects from text with Stable Audio 3 (https://huggingface.co/Comfy-Org/stable-audio-3, Stability AI's
  community licence: read it before selling anything).

---

## Utility layer (used throughout)

- **Python 3** — offline capture analysis, image-diffing the autonomous harness's
  frame grabs, and driving x64dbg-automate. **Phase:** 2–4.
- **A C/C++ toolchain with D3D/DX headers** — to build the mod DLL. **Verify what's
  actually installed; do not assume MSVC** — a mingw/clang toolchain with DX headers is
  a reliable fallback. See [`SETUP.md`](SETUP.md). **Phase:** 1 onward.
- **A hex / binary viewer** — quick structural reads of the binary and dumps.
  **Phase:** 0.
- **Blender + Blender MCP** — https://www.blender.org/download/ and
  https://github.com/ahujasid/mcp-for-blender (MIT, ahujasid). Lets a session build and edit 3D
  scenes in a running Blender: weapon remakes, reference props, mesh work with game-format add-ons.
  **Phase:** 7 (polish and assets).

---

## Quick chooser

| Situation | Reach for |
|---|---|
| Target is an **RE Engine** game | REFramework (turnkey), + EMV-Engine techniques for polish |
| Target is **UE 4.8–5.x** | UEVR (turnkey) |
| Target is **older/other engine** (UE2/UE3, id Tech 5, Dunia, bespoke) | Manual path: proxy DLL + MinHook + x64dbg(-automate); borrow UEVR's runtime/compositor/math for Phases 5–6 |
| Need to **find the camera matrix** | x64dbg + x64dbg-automate + shader reflection (Phase 3) |
| Need to **get our code in-process** | Proxy DLL (winmm/dinput8/version), forward all exports |
| Need to **submit to a headset** | OpenVR/SteamVR or OpenXR (Phase 6) |
| Need a **picture, 3D model, rig or move** | The free makers first (ComfyUI + FLUX, TRELLIS.2, SkinTokens, CMU moves), Meshy last |

## Tools we wrote (in `tools/`)

Small PowerShell and Python utilities that earned their place by being used in real
sessions. Rule for this section is the same as the rest of the toolkit:
**only things actually shipped with, not things that seemed like a good idea.**
Our bigger apps live in their own repos; they are listed after this section.

### `pe-inspect.ps1` — static PE inspection
List/check exports, dump bytes at a virtual address or at an exported symbol.
Reads the file **on disk** — no process, no debugger — so recon works without the
game running, which matters when only the user may launch it.
Use it to confirm a symbol really is exported (a raw string search cannot tell
you that) and to check a function prologue before building an inline hook.

### `capture-window.ps1` — capture a game window to PNG
`PrintWindow` with `PW_RENDERFULLCONTENT`, which works for most D3D windows
and does not need the window foreground. Falls back to a screen copy.
**Use it before every live test.** Inferring game state from a derived number
instead of looking at the frame is a documented way to lose a session.

### `analyze-capture.ps1` — measure a capture
`-Black` reports near-black percentage plus a column profile (measuring
unrendered regions); `-Stereo` reports the horizontal disparity between the two
eyes of a side-by-side capture (measuring the virtual depth of a HUD without a
headset). Its output is **evidence, not a state check** — see above.

### `openxr-probe/xr_probe.py` — will the VR plumbing hold, with no headset and no game?
The one tool here that is Python rather than PowerShell, and the one with dependencies
(`pip install pyopenxr`); it earns the exception because nothing else can answer this
question without a headset. It creates a real OpenXR session against whichever runtime you
point it at, submits N genuine projection-layer frames, and **exits 0 or 1**. The printout
gives the advertised extensions, both eyes' render-target sizes, per-eye FOV and position,
the derived eye separation, the swapchain format, and p50/p95 frame time.

`--runtime <path>` sets `XR_RUNTIME_JSON` **for that process only**, so the machine-wide
runtime is never touched — always prefer it over activating a runtime system-wide.

Each eye is cleared to a different colour on purpose (left purple, right green): a capture
showing one colour in both panes means the eyes are not actually separate. Don't "tidy" that
into a single clear colour.

Idea credit: webhead2oo9's `probe/xr_probe.cpp` — see `CREDITS.md`.

### `hand-freeze/` — the first version of Hand Freeze
The first version (2026-10-13) of the app listed below under **Hand Freeze**, kept here as it was. The
current one, with 32-bit games, single-hand freezing and the right-stick-click freeze, lives in its own
repo, [hand-freeze-vr](https://github.com/TefMeister/hand-freeze-vr). Use that one.

### `menu-o-matic/` — Menu-o-matiC, Move-o-matiC and State-o-matiC
Gets a game from launch to gameplay by itself, by replaying a menu route a person walked once: key presses
plus small screen checkpoints compared by numbers, so a replay looks at nothing until something unexpected
appears. Move-o-matiC adds held keys and camera turns to walk or drive a recorded route; State-o-matiC knows
which screen the game is on. Each game's routes and a `KNOWN.md` of what has been learned about driving it
live in [ai-game-control-profiles](https://github.com/TefMeister/ai-game-control-profiles). Python + Pillow.
Also the `/lanes:menu` command of the Lanes plugin. Since 2026-11-25 it can also drive a game from behind your other
windows (a kept pretend pad, window messages and pictures of the game's own window), and State-o-matiC names a frozen
game's known cause with what to do; since 2026-12-11 a game's files can name its "in play" line and its VR
heartbeat, so a VR game is never called frozen. **Proven on:** twenty-six games with a folder of routes or
control notes so far (2026-12-23; driven from behind the other windows on Village, RE2, RE3, RE4, The Darkness and Tale of Two Wastelands), among them Hard Reset, Alice: Madness Returns, Mad Max, Resident Evil Village, The Darkness, Tale of
Two Wastelands, Condemned 2, Silent Hill 2 (its New Game route checks the screen before each key, since a lost
Enter once ran the credits) and Resident Evil 4 (2023), the newest (first routes, taught main menu and a first
walking route, 2026-11-19).

### Shader readers: `d3d9-ctab.py`, `dxbc-reflect.py`, `dxbc-usage.py`
Read a compiled shader's own description of itself out of any file (game archive, memory dump, capture):
`d3d9-ctab.py` the D3D9 constant tables, `dxbc-reflect.py` the D3D10/11 reflection (constant buffers and
their variables), `dxbc-usage.py` which shader stages use which constant buffer. That is how the view and
projection matrices are found without a debugger (Phase 3).

### `static-disasm.py` — disassemble with nothing running
Engine-agnostic static disassembly helper for the game's executable: find code by bytes or strings and read
it without launching the game. Phase 0 and 3.

### `tdb-read.py` — an RE Engine game's type list, with no game running
Reads the type database an RE Engine exe carries (every class, its fields with offsets and enum values, its methods
with parameters and addresses) straight off disk, the same records REFramework reads in the running game. `find`,
`type` (with `--up` for the parents) and `who` (every field or method whose name matches). Layout version 69
(Resident Evil Village), taken from REFramework's public headers; other versions are refused, not guessed.
Read-only. **Proven on:** Resident Evil Village (2026-11-26), answering "what does this class have" without a launch.

### `list-exports.ps1` — what a DLL or EXE exports
Lists a PE file's exports, optionally filtered by a pattern. The quick first look before a proxy DLL.

### `waitstacks.py` — where do the game's threads wait?
A stack sampler that never freezes the game: every few milliseconds it pauses ONE named thread for well under
a millisecond, reads its call stack, lets it go, and at the end lists the most common stacks per thread. A
thread that is inside a wait in 40 % of its samples spends 40 % of the frame there. Use it instead of a
debugger attach when a frame-time question needs an answer from a running game. Found the Silent Hill 2
frame-time cause (a UEVR plugin rewriting a file six times a frame) on 2026-11-05. `--list` first on a new
engine; the thread-name defaults are Unreal Engine's.

### `xr-refused.py` — did the headset actually take the frames?
Reads a VR mod's log (`--uevr <game>` reads UEVR's own) and says whether the OpenXR runtime refused frames
(`xrEndFrame` / `xrBeginFrame` / `xrWaitFrame` failing). **A refused frame never reaches the headset, so it costs
less: a run whose frames are refused always looks FASTER.** Run it on every run a frame time is read from, with
`--from` / `--to` for the measuring window. `REFUSED` (exit 3) means the number is not a speed result; `STARTUP
BLIP` (exit 4) is the usual few frames refused while a session starts, and frame times after it are real.
Silent Hill 2, 2026-11-06: UEVR's "Early" sync read 11.2 ms in the OpenXR Simulator and 9.7 ms on Virtual Desktop,
and on Virtual Desktop every frame was refused (`XR_ERROR_SWAPCHAIN_RECT_INVALID`, black headset) `[verified-live
2026-11-06, n=1]`.

⚠️ **The simulator is not every headset.** It cannot copy a runtime's own quirks, and UEVR takes a Virtual
Desktop-only path (an extra layer) whenever it sees Virtual Desktop running, which the simulator never triggers
`[inferred-static 2026-11-06, UEVR source]`. So a setting found faster on the simulator that changes how the game
talks to the headset (sync mode, layers, swapchain sizes) is checked once on the real headset, with this tool,
before it goes into a build anyone else gets. The simulator's own frame checks arrived in its 1.6.0; older copies
check nothing (the dev PC had 1.5.x until 2026-11-06).

### `same-build.py` — is this the build we think it is?
Says whether a deployed DLL or EXE was built from the same source as another one, so a test is never run
against a stale copy by mistake.

### Driving a game: `game-harness.py`, `send-key.ps1`, `send-mouse.ps1`, `unreal-nav.ps1`
`game-harness.py` sees a running game window, keys it and mouses it in one tool. `send-key.ps1` sends
keyboard scancodes and `send-mouse.ps1` relative mouse moves (mouse-look) through `SendInput`;
`unreal-nav.ps1` turns to a heading and walks a measured distance, re-measuring the player's position from
the game's log after each step (written for Unreal-era games, usable on any game that logs its pose). Several routes on purpose: each way of sending input
fails silently on some window, so they are layered and measured against a no-input run.

### Pretend gamepads: `virtual-pad.py`, `hold-pads.py`, `pad-session.py`
Virtual XInput controllers through ViGEmBus. `virtual-pad.py` drives a game with one; `hold-pads.py` holds
several plugged in until stopped (for games that need a pad present); `pad-session.py` holds them and runs a
scripted sequence on one.

## Our apps (each in its own repo)

Desktop apps and layers we built for our own VR work. The helper windows (Hand Freeze, Hand Poser, Grip Zones,
Holster Zones, Weapon Poser, Animation & Timing, Window View) are made to be used together from inside the headset.

### Hand Freeze — hold the VR controllers still, in any OpenXR game
- **Link:** https://github.com/TefMeister/hand-freeze-vr (releases; current v6.1)
- **What:** A desktop app plus an OpenXR layer. Freeze the left hand, the right hand or both: after the
  countdown they stay where they were, fixed in the room, while the game runs and the headset tracks. Put the
  controllers down and tune hand poses with the mouse. A right-stick click freezes and unfreezes from inside
  the headset; "Buttons too" holds the buttons as well. 32-bit and 64-bit games since v3.1.
- **Proven on:** the OpenXR Simulator (measured: frozen hands move 0.000 m while the head moves); Visceral RE2
  VR in a real game with buttons held (2026-10-14); the right-stick click worn in Resident Evil Village
  (2026-10-25). OpenXR games only. v6 (one page with the freeze buttons beside the gun's numbered hand spots) worn in
  Village 2026-11-25; v6.1 lets Window View's pointers move while the hands are frozen (checked on the pretend
  headset, not yet worn). Download v6.1 (2026-12-14).

### Hand Poser — pose the player's fingers with sliders
- **Link:** https://github.com/TefMeister/hand-poser-vr (releases; current v0.11)
- **What:** A compact desktop window of joint sliders plus one REFramework script, for RE Engine games. One box
  per finger; move a slider and that joint follows live while the game's animation runs around it. Undo/redo,
  autosave, named builds, one pose per gun, and VR-controller nudges through Window View. The game script loads
  each gun's pose by itself, so the poses work without the app open.
- **Proven on:** its own self-test (56 checks, 2026-11-25, v0.10) and a stand-in game; in use for Visceral RE8's hand
  poses through Window View. Since v0.10 every hand spot has a number (shown on the spot line and shared with the
  other helper windows) and it is steered from the controllers (LT a section, the left stick a slider, the right
  stick tunes). Inspired by alphaZomega's EMV Engine poser.

### Grip Zones — move the places the hand can grip a gun
- **Link:** https://github.com/TefMeister/grip-zones-vr (releases; current v1.9. Called Grab Zones until 2026-10-27)
- **What:** A desktop window for Visceral RE8 (Resident Evil Village VR) and, since 2026-11-29, The Darkness VR (it follows
  whichever game is running and shows only the zones that game names): every place the left hand can take hold
  of a gun (magazine, magazine well, slide, pump, bolt, front grip, shell port) is a zone with sliders for
  position and size, moved live on the gun in the game, per gun or for all guns. One list of the gun's own zones;
  the spheres show by themselves as the left hand comes near. Made to be used inside the headset through Window View.
- **Proven on:** Visceral RE8, built 2026-10-25; self-test 12 checks (2026-11-01; again for v1.7, 2026-11-14, and
  v1.8, 2026-11-25); still being tuned in the headset. v1.8 takes Hand Poser's controller scheme and shows the
  hands' spot numbers.

### Holster Zones — move the holster spots on the body
- **Link:** https://github.com/TefMeister/holster-zones-vr (releases; current v1.4)
- **What:** Grip Zones' sister window, for now for Visceral RE8 (Resident Evil Village VR) only: every place on the
  body where a hand takes something (the four quick-slot spots on the shoulders and hips, the knife, the medicine and
  the ammo pouch) is a row with sliders to move it, and the quick-slot spots and (v1.3) the ammo pouch have a size.
  The open row shows as a sphere in the game, and its title turns green when the hand is inside. **SITTING** moves
  every holster forward together, so they can be reached from a chair. Made to be used inside the headset through
  Window View.
- **Status:** built 2026-11-14 for playing seated; self-test 13 checks pass (v1.3, 2026-11-18); the pouch's size
  slider not yet used in a headset. The knife, medicine and ammo holsters are Andyalpa's, from the RE8 VR work
  Visceral RE8 builds on.

### Weapon Poser — aim, move and size the weapon in your hand, per weapon
- **Link:** https://github.com/TefMeister/weapon-poser-vr (releases; current v1.1, still called Gun Poser. Called Gun
  Poser until 2026-12-08)
- **What:** A small desktop window with six sliders for the gun in the right hand: aim it up or down, left or
  right, roll it, and move it forward, up or sideways in the hand, live in the game; tick ALL GUNS to set what every
  gun starts from. It writes the same numbers as Grip Zones' "gun in the right hand" entry, so the two always agree.
  Made to be used inside the headset through Window View. For now for Visceral RE8 (Resident Evil Village VR) only.
- **Status:** built and tried on a test folder (2026-10-28). Since 2026-12-08 a SIZE slider per weapon (-50 to +50 %),
  checked on pretend controllers and a test folder, not yet tried in the game or worn.

### PCVR Performance Optimizer — the best-looking settings a VR game can hold at your headset's frame rate
- **Link:** https://github.com/TefMeister/pcvr-performance-optimizer (releases; current v0.1.26, 0.x and being built;
  called The Optimizer until 2026-12-12)
- **What:** A desktop window: pick a game and press Start. An AI agent (Claude Code; others untested) launches the
  game, visits its heaviest spots, measures, tunes one setting at a time, proves the result on every spot, leaves
  the best settings in place and closes the game. Every file it changes is backed up; Undo puts them back. Comes with
  its own frame meter (an OpenXR layer) and four game packs so far (Silent Hill 2, Resident Evil Village, The
  Darkness, Tale of Two Wastelands in VR).
- **Proven on:** Silent Hill 2 (the remake, in UEVR), with the pretend headset and once with a real one: two town
  spots from about 67 to an average of 72 frames a second (2026-11-22). Since 0.1.22 a guided mode with you at the
  controls, run on Resident Evil Village (2026-12-12 and 12-14: since
  0.1.26 it also sets Village's own graphics settings and checks what the game really took). Grew out of a hand-run test on Breath of the Wild (BetterVR).

### Animation & Timing — freeze, step and nudge the player's animations
- **Link:** https://github.com/TefMeister/animation-timing-vr
- **What:** A desktop window plus one REFramework script, in Hand Poser's family, for RE Engine games. Hand Poser
  holds a joint still; this one works on motion: freeze the animation playing on the player, step it a frame at a
  time, run it in slow motion, turn a joint on top of it and keep that turn on a frame. With Visceral RE8 it also
  edits the mod's own finger movements and timings frame by frame.
- **Status:** worn in Village (2026-11-24): HOLD A FRAME and the arrows step the LEMI's magazine on its way out;
  movements picked from numbered boxes, plain words instead of changing numbers. Download v0.6 (2026-12-14).

### Window View — your desktop windows inside any OpenXR game
- **Link:** https://github.com/TefMeister/window-view-vr (releases; current v1.17)
- **What:** A desktop app plus an OpenXR layer (D3D11/D3D12, 64-bit and 32-bit games). Any desktop window hangs in
  front of you inside the game, see-through as you like, and can be used with the mouse and keyboard (Page Up /
  Page Down) or the VR controllers while the game only hears the controllers. Since 1.12 a keyboard in the headset
  that both hands type on with their pointers; since 1.13 a laser from each hand (red right, blue left) that clicks
  on any window: the trigger is the left mouse button, A / X the right. This is how Hand Poser, Grip Zones and
  Holster Zones are used without taking the headset off.
- **Proven on:** v1.2 worn in a real headset on the home PC (2026-10-24: "this works really well now!"); v1.9
  worn in Resident Evil Village (2026-10-30), less lag in D3D12 games with six windows open. The 1.12 keyboard on
  the OpenXR Simulator with VR Bench's pretend hands: every key typed once and in order, none lost (2026-11-14). v1.14's
  self-test (52 checks) passes; the lasers and two-handed clicks are not yet seen in a headset or the simulator.
  1.15 to 1.17 (in the v1.17 download, 2026-12-14): a held window tilts and turns on the right stick, a hand Hand
  Freeze holds is left to it, and a carried window can no longer fly away; worn in Village 2026-11-24 and 11-25.

### Enhanced VR Presence — one window for hands, guns and reloads (work in progress)
- **Link:** https://github.com/TefMeister/enhanced-vr-presence (public since 2026-12-23; no download yet, built
  from source with its `build.bat`)
- **What:** The helper windows above growing into one app, the same on the desktop and in the headset: a fly
  camera round the hands and the gun, hands placed by the window instead of a controller, a reload stepped frame
  by frame on a slider, and a tab for grip zones, hand poses and timings.
- **Status:** reaches Resident Evil Village, The Darkness, Silent Hill 2, Condemned 2 and Ashes 2063, mostly
  proven on the pretend headset.

### VR Bench — a robot player for VR games
- **Link:** https://github.com/TefMeister/vr-bench (the layer) · driven by the Lanes plugin's `/lanes:bench`
- **What:** An OpenXR layer that gives a game pretend hands, buttons and sticks read from a file, so a VR game
  can be tested and learned with nobody wearing a headset. Paired with the OpenXR-Simulator above for the head.
- **Status:** the layer works (0.1.2 released; the newest build also answers the short controller paths some
  games ask for, such as Resident Evil Village's); the "look at this" chord for a worn headset is still being built.

### BeG0nE — tools that find and remove VR faults
- **Link:** https://github.com/TefMeister/BeG0nE
- **What:** Recorders a mod wires in, plus readers that turn each headset test into a short report: Camera
  Jitter (stepped, jittery camera; finds rate faults), Ghost Hand (gaps between the real hand and the game's
  hand), Occlusion Drift (two-handed aim drifting), Flickers (single-frame flashes) and Eye Difference (anything
  drawn differently in the left and the right eye). With the Lanes plugin the test is filmed and each jittery
  second is cut out as frames, and the rider files each report by itself.
- **Proven on:** 2,043 reports across our VR mods (2026-12-23: 1,551 Ghost Hand, 492 Camera Jitter), filed by the
  rider by itself; Camera Jitter now keeps a knowledge page that boils every session down to a few patterns; Flickers caught every planted flash on the
  simulator; Eye Difference passes its 16 checks on made-up eye pairs.

### Voxel CubeKit — game models built out of little cubes, in Blender
- **Link:** https://github.com/TefMeister/blender-cubekit (releases; current v0.20.0)
- **What:** A framework and Blender add-on for pixel-style models made of cubes, like pixel art with depth: cubes in
  mixed sizes, every number named, stop-motion animation, straight into the game. Turns a Meshy or TRELLIS.2 model
  into the cube look.
- **Proven on:** every Ashes 2063 weapon, pickup and prop, the Blood guns and Demonic Donut Destruction.

### Skin Checker — make a Meshy hand bend, and check the bend
- **Link:** https://github.com/TefMeister/skin-checker (releases; current v0.2.0)
- **What:** A Blender add-on that rigs a Meshy-made hand or glove so every finger bends, then bends it into a grip,
  a trigger pose and a fist and marks stretched skin, skin through skin, tears and thin joints in red.
- **Proven on:** both Hard Reset VR gloves, which bend cleanly in Blender and are in the game.

### free-mod-animations — free moves and the scripts that make them
- **Link:** https://github.com/TefMeister/free-mod-animations (download the repo; no release needed)
- **What:** A four-legged beast's walk worked out by maths on the bones (fits any four-legged rig), new looks for a
  model without rigging it again, and CMU moves put onto your own rigs; with the SkinTokens Windows patch.
- **Proven on:** the Ashes 2063 Pitfiend's walk (2026-12-13), kept by Tefa.

### Terminal themes — looks for Windows Terminal
- **Link:** https://github.com/TefMeister/terminal-themes (download the repo; no release needed)
- **What:** Small shaders plus colour schemes that change how the terminal looks: the old green monitor (with the
  Lanes banner or a starburst), Ocean, Frequency and Halloween. Still versions exist for the green monitor, lighter
  on the PC. Lanes can put its own look on and take it off again (`/lanes:theme`).
- **Proven on:** our own Claude Code windows, in daily use.

### Lanes — the Claude Code plugin all of this runs in
- **Link:** https://github.com/TefMeister/lanes-plugin (releases; current v0.137.6)
- **What:** Lanes turns Claude Code into a game developer: skills, helper programs and checks for PC VR mods of
  flat-screen games first (from the first look inside the game to the build you wear in the headset), and for game
  development in general: 3D models, sounds, voices and animations, made and tested by Claude itself. Among them: the session lanes, the full scan and the tool check, Menu-o-matiC, VR Bench, the
  BeG0nE rider, the Keeper (the window that does the uploading, 0.108.0), the hand-on to a fresh
  window (`/lanes:next`, 0.118.0) and installers for the apps above (Holster Zones, Weapon Poser and Animation & Timing
  since 0.115.0). It can update itself with no question (the optional `auto_update` extra, 0.117.0). Since 0.120.0
  it runs on one PC as three windows (Developer, Tester, Keeper) with nothing that clashes running twice. Since
  0.135.0 every
  fault gets a number and an owner, and fix rounds (started only by the person) clear them. Since 0.136.0 the free
  local makers above (pictures, 3D models, voices, sound effects) are optional extras, and since 0.137.5 bones and
  moves for the models too; 0.137.0 brought the side-view rule for pictures that become 3D models. Its
  `plugins/lanes/docs/TOOLS.md` lists every outside tool we use, with its maker.
