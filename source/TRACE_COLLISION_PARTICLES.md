# Particle trace collision development

`snow_1024` remains unsupported. It requests standard mode 0, particle killing,
radius scale 1, DEBRIS filtering, and trace accuracy tolerance 256. It also has
random forces and downward initial velocity/gravity; checking only the final
position cannot establish whether its path crossed a surface earlier.

The corrected installed factory is `0x10410494`. Constraint dispatch
`0x101f9740` selects `0x101f8a20` for mode 0 with killing enabled. This branch
uses collision helpers `0x101f6cb0` and `0x101f78a0`; optional confirmation
calls particle-query slot 11. SFM's query implementation is `0x102d3490` in
`ifm.dll`. It delegates to its engine query when configured and enabled;
otherwise it constructs a no-hit trace result. Static inspection alone does
not establish the user's runtime setting or collision geometry filters.

`particle_collision_settings.py` validates the intended standard kill path,
including finite radii, offsets, and trace tolerances. It does not enable the
renderer or change unsupported-effect reporting. The 354-test suite passes.

Remaining implementation requires scene collision geometry with appropriate
Source contents/group filtering, radius-aware traces over the particle's motion
history, persistent death after the first collision, and native Blender tests
that exercise actual intersections. Render-mesh ray tests alone cannot prove
equivalence to Source's BSP and model collision data.

Development now includes `bsp_collision.py` for brush plane/contents extraction
and `particle_brush_trace.py` for convex brush clipping with an axis-aligned
radius hull. Tests cover thin surfaces crossed between samples, expanded-hull
hits, parallel misses, starting inside a brush, nearest-hit selection, and
contents masks. All 361 unit tests pass. Nine vertical traces on the installed
`arena_badlands.bsp` hit brush geometry, and radius-two hulls hit no later than
point traces (`particle_real_map_brush_trace_validation.json`). This does not
prove Source engine trace parity. World-leaf/submodel selection, displacements,
model collision, and persistent particle death integration remain unfinished.

`particle_collision_history.py` now tracks the first impact persistently on
fixed 120 Hz subdivisions. Tests prove that particles remain dead even when
their later trajectory leaves the surface, earlier frame queries retain
pre-impact visibility, and query order does not alter the subdivision path.
The full 364-test suite passes. This is not yet integrated into sprite baking.

The subsequent real-map history test failed its prerequisite: a trace starting
at z=4096 reported start-solid. Inspection of the nine earlier rays showed all
were start-solid. Those results validate finite outputs only, not meaningful
world-surface contact. The reader currently includes submodel brushes in local
coordinates. Before real-map particle validation, select world brushes through
the world model's head node, BSP nodes/leaves, and leaf-brush references; handle
transformed brush entities separately. Do not treat the earlier nine-ray check
as evidence that scene collision behavior works.

Follow-up: `read_world_brushes` now selects brushes through world model zero's
head node, node children, leaves, and leaf-brush indices. A synthetic fixture
proves unreferenced local submodel brushes are excluded. The suite passes 365
tests. The initial real-map trace still started solid after this correction;
therefore the earlier attribution to submodels was not established. Lowering
the trace start from z=4096 to z=512 produced a non-solid start and a surface hit.
Persistent radius-one particle contact then occurred at age 0.109375, matching
the expected planar contact age, and both later and earlier visibility queries
passed (`particle_real_map_collision_history_validation.json`). This validates
the brush/history prototype on that map, not the full Source collision system
or native snow baking.

Development `bake(..., collision_trace=provider)` now integrates persistent
death histories with sprite creation. Without an explicit provider the effect
remains unsupported in normal conversion. The authored snow definition passed
a native probe against a diagnostic horizontal plane 64 Source units below
its initial CP, including particle deaths and 13 saved/reopened frame meshes.
`particle_snow_collision_probe_native_validation.json` records the probe.
The diagnostic plane is not the session's scene geometry; this does not change
the supported-effect count. Production map/model filtering and native tests
with the actual session collision geometry remain required.

The actual `particle test.dmx` snow probe resolved `maps/stage_big.bsp` through
the asset resolver, selected seven world brushes, and killed 2,679 particles
among 4,989 tracked histories. Thirteen native frame meshes saved/reopened.
The probe remains world-brush-only; normal conversion still rejects trace
collision without an explicit development provider. Its frame-60 diagnostic
render is very dim and does not establish SFM appearance parity.

Prepared static brush planes avoid repeated plane validation during sweeps.
All 366 tests pass, including 200 seeded segments compared to the reference
implementation. A 2,000-query `stage_big.bsp` microbenchmark produced identical
results with about 7.1x faster trace calls. Full bake speedup has not been
measured. Evidence: `particle_snow_map_collision_probe_native_validation.json`
and `particle_prepared_brush_trace_benchmark.json` in the output directory.

Evidence in the output directory: `particle_operator_factory_correction.json`,
`particle_collision_dispatch_disassembly.json`,
`particle_collision_trace_helpers.json`, and
`sfm_particle_collision_query_disassembly.json`. Binary inspection was static;
no SFM DLL code was loaded or executed. Release 0.27.84 contains the trace
helpers, but does not enable trace collision in normal conversions.

Further working-tree checks reject dynamic map model entities as well as static
props, brush submodels, displacements and session models before offering the
world-only development provider. Shared collision fades, seeded timing and
control-point strength gates are rejected rather than silently discarded.
All 370 unit tests pass. These additional checks are not packaged yet.

Complete static inspection of helper 0x101f6a30 and the branches beyond the
first return in 0x101f6cb0 found the query mask 0x0200400B, pushed at
0x101f6a98. The world provider now uses that mask rather than solid bit 1.
All 371 tests pass, including individual included bits and an excluded bit.
Evidence: particle_collision_trace_complete_disassembly.json.
Cached-plane tracing, boundary epsilon and full scene coverage remain
outstanding. This mask evidence does not establish Source response parity.

The corrected-mask native probe completed with 13 saved/reopened frame meshes,
4,989 histories and 2,679 collision deaths. An isolated frame-60 render using
the imported session camera contains 135 pixels above RGB 0.01 at 320x180.
It remains dim and is not a Source appearance comparison. Its additive shader
produces color with zero coverage alpha; the pixel check only verifies color.
Evidence: particle_snow_original_camera_probe_render_validation.json.

The new prepare(session, shot, assets) helper resolves the map through the
configured asset mounts, rejects path traversal and unsupported session model
collision, and supplies the guarded provider. The normal worker now requests it
only for enabled trace constraints and records eligibility/failure per shot.
Eligible scenes use approximate kill-on-world-brush collision; unsupported
geometry remains explicitly unsupported. All 374 tests pass. Normal-worker
61-frame integration validation is running; these changes remain unshipped.

## Pending mode-1 cache integration (2026-12-02)

`particle_collision_cache.py` now provides graph-local contexts keyed by the
immediate parent instance and mode. A root shares its context with immediate
children. Grandchildren use their own immediate parent's context. The cache
performs both 26-direction query passes, retains the final pass, suppresses
duplicate local timestamps and refreshes at the CP0 movement threshold.
Different local clocks from delayed children are allowed. Failed provider
queries do not publish incomplete cache state. Start-in-solid queries fail
explicitly because their native normal handling has not been verified.

The scalar response extends the query by the particle radius, uses the returned
fraction on the original displacement and updates both position buffers for
bounce or slide. Ten focused tests exercise real convex-brush intersections,
shared ownership, clock rules, two-pass querying and failure isolation. The
full Python suite passed with 1,008 passed and 63 skipped (1,071 total).

This is a prepared runtime component, not an enabled conversion path. Mode 1
remains rejected by the bake settings. The chronological evaluator still needs
constraint dispatch within Movement Basic, compatible speed limits, the Portal
initialization stack and trail output. Native SIMD rounding, engine trace
filtering and controlled SFM visual comparison remain unverified. No new
particle coverage or release-build claim follows from these unit tests.

The development Graph now accepts an explicit `collision_trace` provider and
binds its per-instance shared caches. It applies one non-killing mode-1 bounce
or slide constraint after Movement Basic and before later authored operators.
Movement Max Velocity is now supported in this solver and reads the resulting
current and previous buffers. Normal bake routing does not supply this provider
to Graph yet, and mode 1 remains rejected by the ordinary collision adapter.

Installed Movement Basic at 0x1027edc0 has 360 reachable instructions with no
unresolved direct branches. Its constraint setup calls vtable slots 28 and 26,
then dispatches slot 27. The collision table at 0x104107ec binds slot 27 to
0x101f9740. Slot 28 at 0x101f9900 returns true for nonzero bounce or slide,
selecting the final pass at 0x1027f2b9..0x1027f33e after the iterative block.
Zero bounce and slide require the separate iterative contract and remain
rejected. The provider's scene filtering and start-in-solid limitations remain.

Six ordered simulator tests verify graph stepping, both bounce buffers, later
speed limiting, immediate-parent cache sharing and independence from output
sampling. The complete suite passed with 1,014 passed and 63 skipped. A headless
Blender 5.2.2 regression retained all eight smoke instances and their expected
birth counts, with zero position difference from the existing approximate
reference. That regression is not a collision render or an SFM parity test.

## Portal mode-1 conversion milestone (2026-12-02)

The ordered solver now supports the complete installed `portal_badsurface`
initialization and motion stack, including consecutive birth warps, CP2 RGB,
trail-duration ramps and sprite trails backed by chronological position history.
Trail lookback interpolates stored positions. Tail color/alpha scaling is
written per corner. This remains approximate Source geometry and simulation.

Normal bake routing now supplies the existing guarded scene provider to this
solver when an enabled mode-1 constraint is present. The graph validates one
non-killing bounce/slide constraint and rejects unsupported cases. Scene gates
still reject session models, static props, displacement surfaces and unsupported
brush entities. Unsupported graphs fall back to the ordinary planner, which
still rejects mode 1 and reports its limitations.

The exact installed single-definition effect emitted 250 particles in batches
of 100/100/50, used CP2 color, reduced trail duration and expired all particles.
The synthetic-floor state comparison differed from empty-world motion in 2,227
sampled positions. A diagnostic render saved/reopened 23 meshes and 1,234 quads
with packed textures and fading tails. The normal DMX worker independently
resolved seven `stage_big` world brushes and reopened 12 sampled meshes with
byte-verified original PCF data and packed textures.

The full Python suite passed with 1,016 passed and 63 skipped. Six changed
Python files compiled. The eight-instance headless Blender smoke regression
retained zero position error against its prior approximate reference. No public
ZIP was built. Evidence: `diagnostics/portal_collision_state_validation_20261202.json`
and `diagnostics/portal_collision_integration_validation_20261202.json`.

These checks establish a Blender output outcome for one installed definition,
not exact SFM visual parity or general collision support. Zero-response
iterative constraints, killing mode 1, start-in-solid queries, native float
precision and additional scene collision geometry remain unverified.

## Single zero-response constraint (2026-12-02)

One non-killing mode-1 constraint with zero bounce and zero slide now uses the
installed iterative-pass contract. `max constraint passes` defaults to 3, as
registered for Movement Basic at instance offset 0x7c. A positive value invokes
this single constraint once: it is marked complete, and the native dirty-reset
loop excludes the constraint itself. Nonpositive values skip the iterative
pass. Nonzero bounce or slide still runs in the separate final pass regardless
of that setting. Multiple constraints remain rejected.

The scheduler/metadata evidence is in
`diagnostics/single_constraint_dispatch_static_20261202.json`. Eight focused
ordered-collision tests passed, including preserved previous position and the
zero/negative pass distinction. The complete suite ran 1,081 tests, with 1,018
passed and 63 skipped. Three changed Python files compiled.

The exact installed `Explosion_Debris001` (TF) and `Explosions_MA_Debris001`
(TF Movies) graphs rendered, saved and reopened with packed textures. The TF
Movies render is dim and only establishes visible output. A third graph,
`halloween_boss_axe_hit_world`, baked but failed the direct-root visibility
threshold and received no output credit. A normal DMX worker independently
reopened 17 meshes using seven `stage_big` brushes. Its mount order selected
the TF Movies `explosion.pcf`, whose packed bytes were verified and recorded
explicitly. That worker result is not attributed to the standalone TF file.

Evidence: `diagnostics/zero_response_collision_validation_20261202.json`.
Source timing, engine trace precision and SFM appearance remain unverified.
No public ZIP was built.

## Collision-driven death preparation (2026-12-02)

The installed non-mode-3 kill callback at 0x101f8a20 has 304 reachable
instructions without unresolved direct branches. Its hit mask writes zero to
the lifetime buffer at collection+0xfc. It preserves current/previous position,
does not apply bounce/slide, and does not enqueue removal or compact the live
list. Stationary lanes are excluded. Confirmation and speed-gated branches
remain outside the prepared converter subset.

The combined fade/decay callback at 0x10270870 has 238 reachable instructions.
It reads the same buffer, compares lifetime <= age, masks expired lanes out of
opacity writes and enqueues their indices for removal. Its converter helper
now accepts zero lifetime as expired at zero or positive age. Negative and
nonfinite lifetime inputs remain rejected.

`ModeOneCache.mark_deaths` prepares this lifetime-only write using the cached
radius-extended query. Five focused tests pass for preserved list membership,
unchanged motion and alpha, hit-only lifetime writes, stationary exclusion,
radius overlap and zero-age expiry. The full suite ran 1,086 tests, with 1,023
passed and 63 skipped. An old test that rejected lifetime zero was updated to
the statically verified expiry behavior.

This helper is not connected to normal Graph collision routing yet. The exact
TF teleport drip stacks run radius, color and spin after Movement Basic and
before the next combined decay. Those operators must handle zero lifetime
without an eager deletion or an unverified replacement lifetime. Their model
birth initializer is also outside the current Graph subset. No new particle
output credit or SFM parity claim was made. Static evidence is in
`diagnostics/collision_death_static_20261202.json` and validation in
`diagnostics/collision_death_preparation_validation_20261202.json`.

## Deferred mode-1 kill integration (2026-12-02)

The ordered graph now binds lifetime-only killing to the shared plane cache.
It retains the zero-lifetime particle until its authored decay operator runs.
Radius Scale and Color Fade preserve current values at nonpositive lifetime,
matching explicit positive-lifetime masks in all inspected native branches.
Roll spin with no stop time continues; positive-age zero-lifetime stop-time
spin applies its minimum rate. Zero-age stop-time spin is explicitly rejected
because the installed arithmetic can produce NaN. Random alpha fades and
lifetime-fit/dual texture animation with cached killing still require dedicated
zero-lifetime validation and are rejected during graph preparation.

Nine focused death tests pass. They cover decay before/after movement, retained
zero-lifetime particles without decay, preserved motion, radius/RGB and ordinary
roll writes. The full Python suite ran 1,090 tests, with 1,027 passed and 63
skipped. A controlled variation of the installed debris stack baked, rendered,
saved and reopened with packed textures both with and without killing. The
kill variation recorded 75 lifetime writes and 188 quads compared to 558 quads
without killing. These are modified diagnostic definitions, not new installed
variant coverage. No live SFM visual comparison or public release ZIP was made.

Evidence: `diagnostics/zero_lifetime_writer_static_20261202.json` and
`diagnostics/deferred_collision_kill_validation_20261202.json`. Exact installed
teleport drips still require model-birth integration; meteor drips require the
parent/noise initialization stack. Their original graphs have not been credited.

## Chronological model births (2026-12-02)

The existing imported-model factory can now supply evaluated hitbox birth
positions to Graph. The birth adapter preserves both position buffers and
converts the binding's world positions into Source units before ordered
movement. Offsets and additive velocity shift the buffers afterward. The
legacy binder receives a birth-only validation view; Graph still validates and
executes every original force, operator and constraint. Model follow/lock and
mixed spatial initializers remain separately guarded.

The exact installed TF `player_dripsred` and `player_drips_blue` definitions
passed an ordinary-baker diagnostic with the saved Hobkin hitbox binding,
synthetic model motion and an explicitly supplied floor tracer. Each emitted
359 births and saved/reopened 36 frame meshes with packed textures. Red recorded
229 lifetime writes and blue 247. Moving the model 0.4 m moved a same-selection
birth point 15.748016 Source units. Both reviewed renders show visible droplets.
The graph modules were retained. These are diagnostic attachments and geometry,
not a conversion of the original authored sessions.

Normal GUI scene validation still rejects unsupported model collision geometry.
This milestone proves model sampling plus an injected supported tracer; it does
not prove that a complete scene containing models is eligible for collision
conversion. The first diagnostic floor was relative to the model root and did
not intersect droplet trajectories. The successful diagnostic positions its
control and floor from the evaluated hitbox bounds, with that condition recorded.

Three focused birth-buffer tests passed. The full suite ran 1,093 tests, with
1,030 passed and 63 skipped. The eight-instance Blender smoke regression stayed
unchanged. Five changed source/test files compiled. No public ZIP was built.
Receipt: `diagnostics/model_collision_drips_validation_20261202.json`.
Source emission-batch pose interpolation, RNG and SFM appearance remain unverified.

## Native trace enablement and model participation (2026-12-02)

Fresh installed IFM inspection confirms that particle query slot 11 at
0x102d3490 delegates only when its underlying query exists and byte 0x10e93fd4
is enabled. Otherwise it returns fraction 1 with cleared start/all-solid flags.
The menu labels this flag `Expensive Particle Sim` with command
`RaycastingParticles`. The installed file initializes it to 1. This does not
establish the current runtime UI state or saved collection-cache contents.

The converter now reports that it assumes this SFM option is enabled, and its
collision report explicitly says the runtime toggle was not captured. This
message is emitted when a scene collision provider is prepared. Changing that
SFM option during simulation can leave existing cached planes until refresh,
so controlled Source comparisons must restart simulation before each pass.

The current client trace route and prior verified entity-filter evidence still
do not establish whether a tool-side DmeGameModel creates an engine collision
proxy. Model RTTI alone cannot answer that. Session-model scene gates remain
unchanged. A native comparison must include a map obstacle as a positive
control, model-present/model-absent runs with identical emitter/camera/clock,
and enabled Expensive Particle Sim after a simulation reset. Do not substitute
Blender render meshes for unverified engine collision shapes.

Receipt: `diagnostics/sfm_trace_toggle_validation_20261202.json`. Its assertions
pin the current IFM hash, trace branch, return fraction, default byte, toggle
callback and menu label. Inspection did not execute the native DLL. Worker
source compiled and all seven scene-collision tests passed. No new build,
Blender render, installed output credit or SFM visual parity claim was made.

## Collision mode 2 (2026-12-02)

Mode 2 now uses its own immediate-parent cache slot. The installed helper
performs one query from CP0 plus the authored offset along (-1000, 0, 0) in
Source coordinates. It records initialization after either a hit or a miss and
never refreshes after that, even if CP0 moves. Mode-1 surrounding-plane refresh
is unchanged. Both modes share the verified scalar response/lifetime-write
paths while retaining separate cache state.

Chronological sphere births also support a nonzero authored control point for
world-space radial motion with zero local velocity. Local orientation on a
nonzero CP, random selection across controls and mixed sphere/box CP placement
remain rejected. This preserves CP1 in the complete TF bullet-impact graphs
instead of replacing it with CP0.

Six mode-2 and three spawn-control tests pass. Four exact TF definitions
(`bullet_impact1_blue_crit`, its `critglow`, and the corresponding red effects)
rendered and reopened with packed textures and their original child graphs.
Synthetic CP0/CP1 motion and a negative-X wall were used. The normal DMX worker
independently reopened 27 meshes for the blue impact and glow child against
seven `stage_big` brushes and verified packed original PCF bytes.

Three Portal paint graphs remain unresolved because they request startup
particles, before the solver can validate their complete lifetime/render stack.
They received no coverage credit. The complete suite ran 1,102 tests, with
1,039 passed and 63 skipped. Seven changed source/test files compiled. No public
ZIP was built and no Blender process remained after testing.

Evidence: `diagnostics/collision_mode_two_static_20261202.json` and
`diagnostics/collision_mode_two_validation_20261202.json`. These establish
recorded Blender output for four installed definition variants, not live SFM
visual parity or complete scene collision support.
<!-- Startup integration, 2026-12-02. -->

Chronological cached-collision simulation now retains a separate `initial_particles`
batch before regular emitter births. Startup particles consume the same capacity,
and retain creation times on the collection's local clock. A negative-delay call
that crosses zero still returns before startup. Initial-only collections remain
active until their particles decay. Installed allocation caps capacity at 5000.

The startup and capacity assertions are recorded in
`diagnostics/particle_startup_static_20261202.json`. The controlled Blender
fixture increased root births from 12 to 15 when three startup particles were
added, preserving the emitter's 12 births. Both variants were rendered, saved,
reopened, and checked for packed textures. This modified fixture earns no
installed-definition coverage credit. Validation is recorded in
`diagnostics/particle_startup_validation_20261202.json`.

The exact Portal paint bounce/speed/erase graphs still fail the chronological
planner's lighting-tint gate. The exact startup smoke candidates also retain
unsupported initializers. No modules were removed to get these graphs through,
and none received new output coverage credit. Generic startup operators,
native random streams and SFM visual parity remain unverified.



## Chronological lighting tint (2026-12-02)

The existing optional BSP map-light provider is now connected to chronological
Color Random birth batches. Queries use the host-step endpoint and the solver's
Source-unit CP buffers, including inherited/operator-written points. Lighting is
sampled once per initializer batch, then the existing blend is applied to each
particle. Parent cache ownership and movement thresholds remain shared. The
legacy birth-time provider is preserved. Reports distinguish these sampling routes.

Static scalar and full five-branch SIMD evidence is retained in
`diagnostics/particle_tint_batch_static_20261202.json`. Six exact Portal paint
components (`paint_splat_{bounce,speed,erase}_01_{A,B}`) rendered with real
`stage_big` BSP lighting, moving controls and a synthetic wall; packed textures
and native save/reopen were verified. A normal short DMX worker independently
converted bounce A, packed the original PCF, and produced a reviewed isolated
render. See `diagnostics/chronological_tint_validation_20261202.json`.

These component tests do not prove the three complete parent effects. The parents
still stop at the guard for collision-cleared lifetimes with lifetime-fit texture
animation. No modules were stripped or guards bypassed. Static map lighting,
Source random streams, cache cadence, dynamic lightstyles and SFM visual parity
retain their documented limits.


## SpriteCard texture clocks after collision deaths (2026-12-02)

The installed SpriteCard draw path uses particle age and animation rates, and
ignores the renderer's `animation_fit_lifetime` checkbox. This also applies to
the supported dual-sequence cycle-rate path. A collision clearing lifetime
therefore does not require dividing texture time by zero. The converter now
uses material-aware texture parameters in both ordinary and chronological
bakes and reports `spritecard_fit_lifetime_ignored` without altering the PCF.

`diagnostics/particle_texture_clock_static_20261202.json` records complete PET
and current IFM draw control-flow, 15 matching draw/helper bodies, the actual
CMaterial RTTI method reading shader flag bit 16, and lifetime-independent
state/UV buffers. Valve's [SpriteCard shader source](https://raw.githubusercontent.com/ValveSoftware/source-sdk-2013/master/src/materialsystem/stdshaders/spritecard.cpp)
identifies that flag as the SpriteCard flag. Current SDK method indices differ
from SFM; the installed method was verified directly rather than assuming a
header vtable index. No native game DLL was loaded or executed.

The exact `paint_splat_bounce_01`, `paint_splat_speed_01`, and
`paint_splat_erase_01` graphs, including their original A/B children, now pass
with real BSP tint and a synthetic wall. Startup and regular emitter births
were both retained (six root births each), and collision death writes were
exercised. All nine full-parent/standalone-component bakes were rendered,
reopened with packed textures and reviewed. A normal short DMX worker test
independently produced 23 frame meshes across all three blue-paint graph
instances, packed the original PCF, and rendered after reopening. See
`diagnostics/particle_texture_clock_validation_20261202.json`.

The diagnostic origin was placed above the map floor so startup lighting does
not begin inside a solid. The existing start-solid lighting guard remains.
CPU lifetime-fit UV-table boundaries remain guarded. Source frame blending,
random streams, lighting and direct SFM image parity retain their limitations.
These output tests do not establish installation-wide support or visual parity.

### Wider installed SpriteCard output checks (2026-12-02)

A material-aware audit of 405 previously unresolved definitions carrying the
lifetime-fit flag found 51 supported full graphs, 285 preflight rejections and
69 using other shaders. All 51 exact original graphs produced visible full
and isolated-root renders and reopened with packed textures. All 102 images
were reviewed at native resolution. These add 46 built-in and five Workshop
definition output records, not claims of direct Source image parity.

The fixtures use moving required control points and three/four-second bakes
sampled every second frame. Real `stage_big` lighting and a synthetic wall are
supplied only to effects requiring those contexts. Four first attempts omitted
an external CP1/CP4 or force-with-lock context; complete unchanged graphs passed
after correcting the fixture. Two glows passed at frame 11 after the diagnostic
selected projected coverage instead of maximum physical area. Their whole live
graphs and shaders were retained; brightness was not changed.

Attachment errors now identify the missing control point. Static control-point
sampling also skips unused sparse bindings, allowing a valid CP4 attachment
with unused CP1–3. Two focused Blender tests cover missing and valid bindings;
the full Python suite reports 1,120 tests, 1,054 passed and 66 Blender-only skips.
The 51-case render batch used moving CP0 and was not repeated after this scoped
static-binding fix. Changed Python files compile; no new executable ZIP was made.

Evidence: `diagnostics/spritecard_fit_remaining_validation_20261202.json`.
Recorded outcomes are now 2,304 of 5,648 variants (40.79%), with 3,344 overall
and 2,884 built-in variants still lacking an output record. Historical output
records are not all current-build retests. Model/parent contexts, more collision
behavior, CPU zero-lifetime texture handling, texture frame blending and direct
SFM visual comparisons remain unfinished.

### Original parent contexts and empty collections (development after 0.28.58)

An inventory audit found 340 unresolved variants with a parent-position
initializer. Original PCF links provide parent contexts for 314 of them, across
212 distinct root graphs. Preflight alone adds no output evidence. Sixteen
complete graphs passed native bake, packed-texture save/reopen and reviewed
renders; isolating their original components adds 16 distinct variant records.
All 45 full/root/component images were reviewed. Two attempted graphs remain
uncredited because children produced no geometry or force combinations remain
unsupported. No parent simulation or PCF modules were invented for these tests.

Empty collections with no emitter or a zero-rate emitter returned before setting
their operator/force lists, which caused reporting to raise an internal error.
Those lists now start empty; active parsing still replaces them. Two regressions
cover zero births, empty records, placement metadata and active-child traversal.
The full suite passes 1,124 tests (1,058 passed, 66 skipped). The eight-instance
recorded smoke-buffer regression retains identical positions and birth counts.
The affected complete DX80 smoke graph also rendered after the fix. This is not
proof of Source renderer or random-stream parity. See
`diagnostics/original_parent_context_validation_20261202.json`.

The latest published build remains 0.28.58. This bookkeeping correction and its
new regression tests are in development source and have not yet been packaged.

### Ordinary parent graph audit and sparse authored controls (development)

All 86 ordinary-bake original parent contexts were tested with their detected
options; material inspection added the spline option for 12 cases. Seven full
graphs passed save/reopen, packed textures and reviewed full/component output,
adding seven component variants. Two dark parent roots were measured against
two matching empty-background renders. The empty renders agreed at the visibility
threshold; background brightness alone never counted as particle presence. A
third faint root stayed below threshold and received no new credit.

`Set Control Point Positions` now fills an authored target slot when the slot is
`None` inside an otherwise populated control array. It uses the same generated
binding format as a target beyond the end of the array. Unrelated controls and
the original imported objects remain unchanged. Three Blender transform tests
pass, including the new sparse-slot regression; the exact original rainbow
operator was checked before and after the correction. All four affected rainbow
graphs advance past the internal error but retain unsupported motion features.

Six additional context tests supplied independent RGB data controls for CP9/10.
They passed the missing-input checks but still fail distance-remapping or
attachment gates; they earn no output credit. Full suite: 1,125 tests, 1,058
passed and 67 skipped outside Blender. See
`diagnostics/ordinary_parent_context_validation_20261202.json` for all original
results and scoped follow-ups. No shader or authored PCF module was removed.

Movement Rotate Particle Around Axis, rotated/locked motion, distance constraints,
some noise and force timing still require implementation or native verification.
Source random streams and direct SFM image parity remain unverified. No new ZIP
was produced by this audit; the latest published release remains 0.28.58.
