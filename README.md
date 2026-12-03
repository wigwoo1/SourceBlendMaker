# SourceBlendMaker

Windows GUI for converting saved Source Filmmaker DMX sessions into Blender projects.

Current verified Windows build: **0.28.62**. Download the Windows ZIP from [Releases](https://github.com/wigwoo1/SourceBlendMaker/releases/latest), extract the whole folder, and run `SourceBlendMaker.exe`.

## Features

- Models, materials and overrides, maps, skyboxes, cameras, sound, model animation and flex animation, where supported.
- Individual shot scenes and a continuous master timeline.
- Batch conversion, folder queues, live console, project packing and camera setup.
- Configurable animation keyframe sampling with interpolation at the chosen playback rate.
- Optional particle motion physics, sprite gravity and eligible collisions, with manual rebaking inside Blender.
- Particle conversion, authored-effect scanner, lighting and multiple experimental particle behaviors.

## Status and limitations

This is an actively developed converter. SFM shaders, particles, timing, lighting and animation do not all have exact Blender equivalents. Review conversion reports and test representative renders.

The last reconciled installed-particle report records 2,345 visible and 3 expected-empty outcomes among 5,648 distinct definition-content variants (41.57% recorded outcome coverage), leaving 3,300 unresolved, including 2,846 built-in variants. This is not overall goal completion or proof of visual parity. Two exact built-in TF variants (rainbow arc v4A/v4B) were newly credited after eight individual branch renders across four PCF files; see [the reconciliation receipt](PARTICLE_COVERAGE_RECONCILIATION.json).

Version 0.28.62 adds a supported no-trace distance-to-control-point alpha remap and ordered scalar oscillation in the chronological particle simulator. The investigation exercised axis rotation in four complete original TF `pyrotaunt_rainbow` graphs (21 or 22 graph definitions each); all four saved, reopened with packed textures, and rendered visibly. Eight v4A/v4B branch subgraphs also passed. Synthetic external control points were used, so exact SFM parity and each child�s individual visibility were not established. Line-of-sight tracing and unsupported initializer order remain gated. See [release notes](source/RELEASE_NOTES_0.28.62.txt), [axis rotation](source/PARTICLE_AXIS_ROTATION.txt), and [distance initializer](source/PARTICLE_DISTANCE_INITIALIZER.txt).

Build validation included 1,171 Blender regression tests plus four GUI-focused tests, and source compilation. These results do not establish compatibility for every particle in an SFM installation. See [build validation](BUILD_VALIDATION.json).

## Assets and dependencies

You must supply your own Source Filmmaker installation and required assets. Original game files, workshop assets, personal sessions and converted projects are not included.

The project uses a modified vendored copy of [SourceIO](https://github.com/REDxEYE/SourceIO), retaining upstream license notices. The DMX parser retains Tom Edwards�s MIT notice.

## Source and building

The application, tests, required data and vendored dependencies are in `source/`. `SOURCE_MANIFEST.json` lists SHA-256 hashes for the published files.

To run from source on Windows, install Python 3.12 with Tcl/Tk and Blender 5.2, then run `python source/app.py`. Select your local Blender executable and SFM installation in the GUI.

To build the Windows folder distribution:

```powershell
python -m pip install -r requirements-build.txt
python build_windows.py
```

The result is `dist/SourceBlendMaker/`. Keep the executable, scripts, dependencies and runtime files together.

## Publishing

Windows ZIPs are distributed as GitHub release assets, not committed into Git history. The repository intentionally excludes local settings, user sessions, SFM/game/workshop assets and generated converted projects. Bundled `.blend` files under SourceIO are upstream shader-library resources, not user projects.

