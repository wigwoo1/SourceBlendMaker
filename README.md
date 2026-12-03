# SourceBlendMaker

Windows GUI for converting saved Source Filmmaker DMX sessions into Blender projects.

Current verified Windows build: **0.28.58**. Download the Windows ZIP from [Releases](https://github.com/wigwoo1/SourceBlendMaker/releases/latest). Extract the entire folder and run `SourceBlendMaker.exe`.

## Features

- Models, materials and material overrides, maps, skyboxes, cameras, sound, model animation and facial flex animation, where supported.
- Individual shot scenes and a continuous master timeline.
- Batch conversion, folder queues, live console output and project packing.
- Animation keyframe sampling with interpolation while retaining playback frame rate.
- Optional experimental sprite gravity and bouncing against static and eligible translating meshes, with portable manual rebaking inside Blender. See [physics instructions](source/PARTICLE_PHYSICS.txt) for limitations.
- Particle conversion with explicit experimental options and a scanner that identifies authored particle features, including child effects.

## Status and limitations

This is an actively developed converter. Source shaders, particles, timing, lighting and animation features do not all have exact Blender equivalents. Review conversion warnings and test representative renders.

Recorded installed-particle output coverage is 40.95%, with 3,335 unresolved definition variants (2,876 built-in). This measures recorded output outcomes, not exact SFM visual matching or overall project completion. Historical receipts are not all current-build retests.

Version 0.28.58 includes the tested ordered particle collection work, separate startup births, supported BSP tint sampling, SpriteCard age-based texture playback, attachment error handling and resolved-PCF packing after fallback lookup. Experimental combinations remain opt-in and may be rejected. See the [release notes](source/RELEASE_NOTES_0.28.58.txt).

Validation: 1,056 Python tests passed and 66 were skipped outside Blender, both in the development source and extracted release. GUI startup, ZIP integrity and 877 packaged source-file comparisons passed. Two short DMX conversions using the extracted worker produced 27 and 23 particle frame meshes, reopened with packed textures and original PCF bytes, and rendered visibly. The capture utility and instructions are included; local diagnostic reports and user sessions are excluded. See [build validation](BUILD_VALIDATION.json). Exact SFM visual parity remains unverified.

## Assets and dependencies

You must supply your own Source Filmmaker installation and required assets. Original game files, workshop assets, personal sessions and converted projects are not included.

The project uses a modified vendored copy of [SourceIO](https://github.com/REDxEYE/SourceIO), retaining its upstream license notices. The DMX parser retains Tom Edwards's MIT notice.

## Source and building

The current application, tests, required data and vendored dependencies are in `source/`. The snapshot matches version 0.28.58. `SOURCE_MANIFEST.json` records each published source file's SHA-256.

To run from source on Windows, install Python 3.12 with Tcl/Tk and Blender 5.2, then run `python source/app.py`. Select your local Blender executable and SFM installation in the GUI.

To build the Windows folder distribution:

```powershell
python -m pip install -r requirements-build.txt
python build_windows.py
```

The result is `dist/SourceBlendMaker/`. Keep its executable, scripts, dependencies and runtime files together. The GUI starts a separate Blender process for conversion.

For the standard unit suite:

```powershell
$env:PYTHONPATH = (Resolve-Path source).Path
python -m unittest discover -s source/tests
```

Tests needing Blender or original local game assets are separate or skipped outside their native environment. Some historical diagnostic scripts contain the developer's old asset paths; configure your own installations for native testing.

## Publishing

Source is synchronized from the development workspace after review and testing. Windows ZIPs are distributed as release assets rather than committed to Git history. The 0.28.50 release also includes retained 0.28.48 and 0.28.49 binaries for reference; the source snapshot/tag corresponds to 0.28.50 only. Daily synchronization is maintained separately from application releases.

This repository intentionally excludes local settings, conversion diagnostics, user sessions, SFM/game/workshop assets and generated converted projects. The `.blend` files under SourceIO's bundled assets are upstream shader-library resources, not user projects.

