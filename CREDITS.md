# Credits & Attribution

This toolkit is a distillation of reverse-engineering and VR-modding work built on the
public research, tools, and creative work of many people who came before us. None of it
would be possible without them. We list every tool, framework, and prior work the kit
depends on or draws from below — by name or handle, as accurately as we could verify —
including those that helped only as inspiration.

If we've missed someone, the omission is a mistake, not a slight. See the "Get
credited, or ask us to stop" section at the bottom.

> No original game files or assets are included in this repository or any of ours. We
> mod games we legitimately own; all rights to those games belong to their owners.

## Tools, frameworks & prior research this toolkit builds on

| Source / Work | Creator(s) | Link |
|---|---|---|
| REFramework — mod loader, Lua/C++ scripting, and generic 6DOF VR for RE Engine games; the foothold for our RE Engine work | praydog | https://github.com/praydog/REFramework |
| The REFramework Book (Lua scripting API docs) | cursey and REFramework contributors | https://cursey.github.io/reframework-book/ |
| REFramework API / TDB / VM reference | praydog and contributors | https://refdocs.praydog.com/ |
| `RE8VR.cpp` / `FirstPerson.cpp` (reference implementations for per-pass render flags & RE2 first-person joint handling) | praydog | https://github.com/praydog/REFramework |
| UEVR — Unreal Engine (4.8–5.x) VR injector; reused as reference for the engine-agnostic runtime/compositor/math layers | praydog | https://github.com/praydog/UEVR |
| MinHook — function-hooking library | Tsuda Kageyu (TsudaKageyu) and contributors | https://github.com/TsudaKageyu/minhook |
| x64dbg — debugger | mrexodia, Sigma, tr4ceflow, Dreg, Nukem, Herz3h, torusrxxx, and the x64dbg contributor community | https://github.com/x64dbg/x64dbg |
| x64dbg-automate — remote-automation plugin + Python client (and the x64dbg MCP server) | dariushoule (Darius Houle) | https://github.com/dariushoule/x64dbg-automate |
| Ghidrust — Rust reverse-engineering toolkit with a decompiler and MCP server; used to decompile game functions statically. Apache-2.0 | oofz | https://github.com/oofz/Ghidrust |
| MCP for Blender (formerly blender-mcp) — lets Claude drive Blender. MIT | ahujasid and contributors | https://github.com/ahujasid/mcp-for-blender |
| Blender — 3D suite | the Blender Foundation and community | https://www.blender.org/ |
| x64dbg-skills — reverse-engineering skill guides for Claude Code | dariushoule (Darius Houle) | https://github.com/dariushoule/x64dbg-skills |
| Superpowers — the Claude Code skills framework we work inside | Jesse Vincent (GitHub: obra) and contributors at Prime Radiant | https://github.com/obra/superpowers |
| EMV-Engine — REFramework Lua toolkit; a hook-timing technique from its bone-posing tool was studied and reused (as technique, not copied code). MIT licensed. | alphaZomega (alphazolam) | https://github.com/alphazolam/EMV-Engine |
| EMV-Engine-SILVER — actively-maintained fork of EMV-Engine | SilverEzredes | https://github.com/SilverEzredes/EMV-Engine-SILVER |
| OpenVR / SteamVR — VR runtime & compositor target | Valve | https://github.com/ValveSoftware/openvr |
| OpenXR — cross-vendor VR runtime standard | The Khronos Group and contributors | https://www.khronos.org/openxr/ |
| R.E.A.L. VR mods (alternate-eye D3D injection *concept* only — GTA V repo is source-available but unlicensed/all-rights-reserved; framework free w/ donations since Mar 2026, Cyberpunk 2077 excluded; no code, gated, or proprietary material used) | Luke Ross | https://github.com/LukeRoss00/gta5-real-mod · https://www.patreon.com/realvr |
| vorpX — commercial VR injection driver, referenced only as public prior art (closed source; no code inspected or reused) | Ralf Ostertag / Animation Labs | https://www.vorpx.com |
| OpenXR-Simulator — a desktop OpenXR runtime that renders a VR app into a window, so stereo work can be developed and measured with no headset attached. MIT | elliotttate (original), extended by webhead2oo9 (Vulkan backend, ten measured headset profiles, real `xrEndFrame` timing, 32-bit runtime, and the MCP server); fholger keeps another fork | https://github.com/elliotttate/OpenXR-Simulator · https://github.com/webhead2oo9/OpenXR-Simulator · https://github.com/fholger/OpenXR-Simulator |
| RE Engine MCP — reads and changes a running RE Engine game's live objects through REFramework. MIT | praydog | https://github.com/praydog/re-engine-mcp |
| UEVR-MCP — the same for Unreal Engine games running UEVR | elliotttate | https://github.com/elliotttate/uevr-mcp |
| gimp-mcp — lets Claude work inside a running GIMP. GPL-3.0 | maorcc | https://github.com/maorcc/gimp-mcp |
| f4decomp — the shared rebuild of Fallout 4's code; its connector lets Claude take part | the f4decomp project | https://f4decomp.com/agents.md |
| fnv-mcp — the live connector for Fallout: New Vegas (built on geck-mcp-nv by 2Shay) | HUNK2 | https://github.com/HUNK2/fnv-mcp |
| The "runtime probe" idea behind `tools/openxr-probe/` — replay the exact API sequence a mod depends on and make the answer an exit code. Studied as a technique from `probe/xr_probe.cpp`; our version is written from scratch in Python, no code copied | webhead2oo9 | https://github.com/webhead2oo9/OpenXR-Simulator |
| pyopenxr — Python bindings for OpenXR, which `tools/openxr-probe/` is built on | Christopher Bruns (cmbruns) and contributors | https://github.com/cmbruns/pyopenxr |
| ComfyUI — runs the picture and sound models on our own card. GPL-3.0 | Comfy Org and contributors | https://github.com/Comfy-Org/ComfyUI |
| FLUX.1 schnell — pictures from text. Apache-2.0 | Black Forest Labs | https://huggingface.co/black-forest-labs/FLUX.1-schnell |
| TRELLIS.2 — a picture into a textured 3D model. MIT | Microsoft | https://github.com/microsoft/TRELLIS.2 |
| ComfyUI-Trellis2 — the Windows code and smaller model we run TRELLIS.2 from | visualbruno | https://github.com/visualbruno/ComfyUI-Trellis2 |
| GeForce 50-series builds of TRELLIS.2's parts | MakitaToki | https://github.com/MakitaToki/trellis2-blackwell-wheels |
| SkinTokens — automatic rigging (successor of UniRig). MIT | VAST-AI-Research and Tsinghua University | https://github.com/VAST-AI-Research/SkinTokens |
| CMU Graphics Lab Motion Capture Database — "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217." | Carnegie Mellon University; BVH conversion by Bruce Hahne | https://mocap.cs.cmu.edu |
| Kokoro — voices from text. Apache-2.0 | hexgrad | https://github.com/hexgrad/kokoro |
| Chatterbox — voices from text, or copied from a recording. MIT | Resemble AI | https://github.com/resemble-ai/chatterbox |
| Stable Audio 3 — sound effects from text. Stability AI community licence | Stability AI | https://huggingface.co/Comfy-Org/stable-audio-3 |
| Meshy — 3D models, texturing, rigging and moves, with its official Claude connector | Meshy | https://www.meshy.ai |
| AI development assistance | Claude (Anthropic) | https://www.anthropic.com |

Project lead and author: **TefMeister**.

Where a handle or attribution above is uncertain, we've said so or linked the source so
anyone can check it. If you can correct or confirm a detail, please open a GitHub issue
— we'd much rather fix it than leave it wrong.

## Get credited, or ask us to stop

**If you helped and are not credited:** if you contributed anything to this work — code,
research, tools, documentation, or even just an idea that inspired part of it — and you
don't see yourself credited above, that's an oversight on our part, not a judgement
about your contribution. Please open a GitHub issue on this repository and we'll correct
the credits as soon as possible.

**If you want your work removed or not used:** if you're credited or referenced here and
you'd rather not be, open a GitHub issue and tell us
**exactly what to remove**. We'll do it promptly — no argument, no delay, and no need to
prove ownership or explain why — and find another way to do the job that doesn't rely on
your material. To be clear about how we work: we **learn techniques and credit their
authors; we do not copy or reuse anyone's actual code or files**, regardless of license
or price. This is your work; we're only grateful to have learned from it.
