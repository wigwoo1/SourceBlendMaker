SourceBlendMaker 0.28.62

Chronological particle updates: verified vector motion, authored nonzero box
control points and four native operator aliases. Optional fading translation
locks and connected rope geometry are now available in the chronological bake
when their existing experimental options and graph constraints allow them.
Four complete original rainbow-arc graphs baked, saved/reopened and rendered
with all four branches. Larger rainbow roots and other unsupported graph
combinations remain gated. See PARTICLE_CHRONOLOGICAL_VECTOR.txt and
PARTICLE_CHRONOLOGICAL_ATTACHMENT.txt for details and limitations.

0.28.62 adds a no-trace distance-to-control-point alpha initializer to the
chronological particle path and applies full scalar oscillation in that ordered
simulation. Four complete original TF pyrotaunt_rainbow graphs (21/22
definitions each) baked, saved/reopened with packed textures, and rendered
visibly. Their external control points were synthetic; per-child visibility and
exact SFM parity were not established. See PARTICLE_DISTANCE_INITIALIZER.txt.

Recorded output coverage: 2,343 visible plus three expected-empty outcomes
across 5,648 distinct installed definition-content variants (41.54%). There
are 3,302 unresolved variants, including 2,848 built-in variants. Historical
receipts are not all current-build retests. These counts are not overall goal
completion or proof of exact SFM visual parity. See PARTICLE_INSTALL_COVERAGE.md.
0.28.60: Supported Movement Rotate Particle Around Axis graphs
now rotate current and previous position buffers in authored operator order.
World axes, evaluated local CP orientations and operator-strength fades are
handled on the collection clock. Seven unchanged original graphs passed native
bake/save/reopen/render checks. Other unsupported graph modules remain gated.
Reconvert to apply this feature. See PARTICLE_AXIS_ROTATION.txt.

0.28.59: Prevent internal errors in supported linked particle graphs with empty
parent collections, and in Set Control Point Positions when an authored target
fills a gap in the session control list. Only explicitly authored targets are
created; unrelated imported controls are preserved. Reconvert to apply these
fixes. Axis rotation and other unsupported operators remain unsupported.
See RELEASE_NOTES_0.28.59.txt for validation scope and remaining limitations.

0.28.58 resource fix: When a recorded particle-file reference is missing or
outdated, a successful fallback lookup now also packs the actual resolved PCF.
The original reference and its warning remain in the report. A short DMX test
reopened with packed textures and the resolved PCF matching the installed bytes.
See diagnostics/spritecard_pull_options_validation_20261202.json. This source
change is included in version 0.28.58.

Development build: Supported linked smoke and fire collections now share an
ordered simulation during normal conversion. The importer keeps authored child
delays, transfers live parent positions and velocity, and bakes the original
animated sprite materials. This was tested on both TF versions of
fireSmoke_collumnP and on Workshop effects with full translation locks on
control point zero and ordered random alpha fades. The path runs on a 15 ms
clock for continuously active systems at normal speed. Other combinations
use existing conversion paths.
For linked effects that use both pull and translation locks, enable Experimental
particle pull forces and Experimental particle forces with translation locks.
Supported pull targets can follow an imported control point or an authored local
offset. Local-space force scaling and exact Source motion remain unverified.
Added Blender particle physics uses its existing bake path. Source startup
timing, random streams, and exact visual matching are still unverified.

0.28.57: Correct sphere directional bias and radial velocity alignment across
regular, ordered, and maintained particle sampling. Honor random-speed exponents.
Source RNG and full visual parity remain approximate. See PARTICLE_SPHERE.txt.

0.28.56: Corrected combined particle fading in baked output, ordered opacity history,
and maintained-count sprite nodes. Fades use smooth birth-opacity writes and
preserve values between active intervals. Cached opacity histories avoid replaying
completed ticks. Source timing/RNG and exact visual parity remain unverified;
this uses the converter's approximate 120 Hz history. Existing unsupported
particles remain unsupported. See PARTICLE_FADING.txt for validation and limits.

0.28.55: Added physics can optionally include eligible linearly translating collider meshes. Particle birth/clock metadata binds global shot time to collider poses, with cached evaluated translations and portable rebaking. Off by default. Rotation, scale animation, deformation, drivers, constraints, nonlinear interpolation and paused/non-unit particle clocks remain unsupported. See PARTICLE_PHYSICS.txt.
0.28.54: Optional experimental gravity, bounce, friction and collision-size controls for supported sprite particles. Static evaluated mesh collisions and portable manual rebake scripts are saved in the blend. Moving colliders and unsupported particle paths are excluded/reported. Off by default. See PARTICLE_PHYSICS.txt for instructions, cost and limitations.
0.28.53: Spatial brush filtering accelerates existing particle collision queries. On the original project map, 1200 queries (753 hits) matched the previous full scan exactly and ran 7.1x faster in one isolated benchmark. This is not a full conversion speed measurement. Session-model collision, bounce and editable Blender particle physics are not added by this release.
0.28.52: Particle kill traces now include supported static, axis-aligned func_brush entities using translated BSP collision planes and authored solidity. Named, parented, rotated, filtered, unresolved, model and displacement collision remains unsupported. Verified the original booty map: 17 entities, 1440 brushes, 340 translation comparisons. Original embedded snow definition passed a synthetic-floor native bake and save/reopen test. This does not verify the complete session or Source engine parity. See STATIC_BRUSH_COLLISION.txt.
0.28.44: UnlitGeneric sprite trails now preserve animated signed widths, use the installed CPU half-width/camera-relative corner layout and retain the signed radius-to-length constraint. Full width oscillation on GPU spline materials and trail roll remain explicitly unsupported. Native tests cover negative widths, UV/alpha preservation, unchanged motion and save/reopen. See TRAIL_WIDTH_SUPPORT.txt for evidence and limitations.
0.28.42: Primary Sequence Random now preserves the installed signed-span, float32 multiplication and truncation arithmetic, including authored reversed bounds. The common 3..0 case chooses 3 or 2 instead of being rejected or sorted. Arithmetic matches 266,240 samples across 65 installed ranges. Native UV/save-reopen tests preserve both atlas choices. Original HL2 and Portal 2 water_splash_02_droplets Version #2 effects now bake and visibly render with synthetic controls. Reversed shuffle/linear contexts and sequence-lifetime combinations remain unsupported. Source RNG/tick and SFM visual parity remain unverified.
0.28.41: Full scalar opacity oscillation now works on ordinary sprite trails, using the existing ordered alpha history. Missing rate min/max (0) and frequency min/max (1) are restored from verified installed SFM metadata, rather than rejected. Original Portal 2 robot_fx.pcf / bot_death_B_sparkles_1 now bakes, saves/reopens and visibly renders with synthetic controls. Trail radius/roll oscillation, repeated movement operators, exact Source RNG/tick phase and SFM image parity remain unverified or explicitly unsupported. No extra GUI option is required.
0.28.40: Supported dual-sequence SpriteCard particles now preserve the independent secondary sequence, four animated texture UV sets, frame interpolation, secondary zoom, and all three basic sequence blend modes. The installed shader reads MAXLUMFRAMEBLEND1 for both frame-max flags; an authored MAXLUMFRAMEBLEND2 alone is retained for diagnostics and does not incorrectly reject the common vistasmoke material. Experimental force/translation-lock particles now retain a sampled attachment fade for each birth. The complete original HL2 burning_engine_01 graph bakes all three rendering components, saves/reopens, and each component renders visibly with synthetic controls. This does not prove exact Source RNG, timing, filtering, depth/screen fades or visual parity. Fit-lifetime/FPS dual clocks, missing-sequence aliases, max-luminance blending, extra textures and untraced material modes remain explicitly unsupported. Native master cameras from 0.28.38 remain included.
0.28.39: Animated SpriteCard particles now use the material's $orientation, with separate roll and yaw attributes. Camera-facing yaw tilts the sprite; upright yaw turns it about world Z; the ground orientation ignores yaw, matching decoded installed shader math. Random yaw and yaw-flip birth writes retain their authored order, including the ordered noise adapter. Traced CPU upright/ground sprites ignore yaw; other renderers retain their prior approximations. Normal-directed SpriteCards and custom ground orientation matrices remain explicitly unsupported. Shader arithmetic was checked at 1,800 randomized vertices. Original HL2 and Portal 2 water_splash_03 hierarchies now bake all 4 and 9 rendering components respectively, save/reopen and render in Blender. These diagnostics use synthetic controls and do not prove exact SFM random streams, timing, GPU rounding, screen-size fades or visual parity. Native master cameras from 0.28.38 are included.
0.28.38: Every converted shot now receives an independent master-timeline camera with native camera markers at the shot cuts. Camera and lens actions, including camera-parent motion, are retimed through shared Blender NLA strips without duplicate animation keys or scripts. Constrained cameras, drivers and focus-object targets use a per-output-frame evaluated bake. Original shot scenes and sequencer rendering are preserved. Five native Blender tests cover shot order, cuts, parent/lens animation, subframes, trim/source offsets, camera overrides, constraints/focus, missing cameras and save/reopen; actual sequencer rendering verifies the source-time mapping.
0.28.37: Added supported Cull when crossing plane conversion with shared death history for capacity admission, rendering and parent snapshots. Original fade lifetimes are preserved. Fixed birth-relative 120 Hz history approximates SFM timing; exact tick phase and boundary rounding remain unverified. Maintained emitters, model motion, locks, constraints, delayed lifespan decay and motion/CP writes after culling remain explicitly unsupported in combination with plane culling. Empty particle frame meshes are omitted. Five native culling tests and four existing child-control-point regressions passed; full suite 765 tests, 13 skipped.
0.28.36: Correct RGB565 endpoint expansion for static 2D DXT1/DXT3/DXT5 VTF texture imports, including the single-frame import path. Native alpha is preserved. Animated, cubemap, volume and other texture formats retain the existing decoder path. Eight focused tests and 300 independent random-block comparisons passed; installed wispy_smoke2 matches independent RGBA decoding exactly.
0.28.35: Corrected release staging to include Python package folders used by the external Blender worker. This restores the packaged experimental particle tint lighting imports. Camera and particle behavior otherwise follow 0.28.34.
0.28.34: Experimental parent-particle spawning now also copies supported parent particle positions into child control points. Position-only sources with one birth time are supported; repeated-birth feedback, orientation copying and CP-dependent source motion remain explicitly unsupported. The full DX80 smoke-column graph still needs velocity inheritance, secondary sequence and scaled-emission support. See PARTICLE_INSTALL_COVERAGE.md for full inventory counts; the previously reported three remaining cases refer only to the supported subset.
0.28.33: Root particle definitions with no emitter, no initial particles, no parent-particle initializer, and no child links are recorded as intentionally empty instead of producing a conversion failure. Other particle definitions retain their existing simulation path.
0.28.32: Added an optional animation keyframe rate setting. For example, choosing 30 FPS on a 60 FPS session reduces model transform, bone, and facial-flex keys while keeping the Blender timeline at 60 FPS; Blender interpolates between retained keys. A 60-to-30 Blender curve test reduced 61 keys to 31, preserved endpoints, and evaluated an in-between frame correctly. Particle and other non-model curves are unaffected. All 708 unit tests pass (4 skipped).

0.28.31: The converter now lets you choose whether the Open in Blender button starts in the continuous SFM Timeline workspace or the first individual shot. Every shot remains as its own scene, and the master scene sequences them for playback. The master edit rendered across a two-shot cut and survived save/reopen in Blender 5.2.2. Current F-drive particle audit: 1,867/1,903 eligible variants have visible diagnostic receipts; 36 eligible gaps remain. Across all 5,648 variants, 1,876 have visible receipts and 3,772 lack visible-render evidence. Current-source batch 44 passed 10/10. All 704 unit tests pass (4 skipped).

0.28.29: Repeated Sequence Random particle initializers now keep independent collection contexts and write sequence values in authored initializer order. Repeated sequence writers combined with sequence-reading initializers still fail closed pending ordered history. Blender 5.2.2 parsed the installed TF PCF blood_impact_green_01, accepted its plan, and sampled a birth through both contexts; no visible render receipt yet. All 702 unit tests pass (4 skipped). Current F-drive coverage: 1,853/1,864 eligible definition variants have visible recorded renders; 11 remain unverified.

0.28.28: Added an opt-in experimental ordered twist-force path that can retain full translation attachment for effects using Movement Basic plus Movement Lock to Control Point. Blender 5.2.2 generated geometry, saved/reopened, and rendered utaunt_tornado_debris visibly; lock rotation, exact Source tick/RNG parity and visual parity remain unverified. The path is only activated by the existing experimental translation-lock option. Updated particle audit: 1,864 eligible variants attempted; 1,578 have visible recorded diagnostics. hnuke_column_a remains unverified because its isolated diagnostic renders near-black. All 699 unit tests pass (4 skipped).
0.28.27: Full scalar radius oscillators may cross zero without aborting the particle bake; the signed billboard size is retained and zero-sized trail samples are filtered by magnitude. Verified with Blender 5.2.2 save/reopen and visible close-up renders for TF2 mvm_pow_gold_seq_firework2 and mvm_pow_gold_seq_firework_mid; Source random-stream and exact visual parity remain approximate. Added a regression test; all 699 unit tests pass (4 skipped). Installed F-drive audit: all 1,864 plan/material-eligible definition variants have been attempted across builds; 1,577 have a visible recorded diagnostic. This is not full Source visual parity or child-graph coverage. Remaining current exceptions include low-intensity hnuke_column_a and utaunt_tornado_debris twist+translation-lock history.
0.28.23: Added a bounded ordered scalar-remap path for Source particle creation-time (field 8) to rotation-speed (field 5) writes. TF2 god_rays and its god_rays_fog child now both bake nondegenerate geometry, save/reopen, and render visibly in isolated Blender 5.2.2 EEVEE checks (100 root births/700 faces; 10 child births/344 faces). Operator order is retained with an approximate one-tick correction at 120 Hz; exact Source timing/visual parity is unverified. The onedir GUI executable is carried forward unchanged because app.py did not change. All 695 unit tests pass (2 skipped).

0.28.22: Additive Sprite/SpriteCard particle materials use Blender EEVEE BLENDED surface mode so their existing emission-plus-transparency shader remains visible; non-additive particles retain DITHERED mode. Native Blender 5.2.2 bake, save/reopen and isolated EEVEE render verified with TF2 Explosion_ShockWave_01.



