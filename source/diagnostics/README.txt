Current-shot SFM diagnostic (experimental)

sourceblendmaker_capture.py reads current shot element values and writes JSON.
It leaves the rig and session attributes unchanged. It does not export evaluated
mesh vertices, change the current frame, or establish renderer equivalence.
The capture logic has isolated tests; running inside SFM remains unverified.

In SFM, open the affected session and select the desired shot/frame. Run the
script with SFM's Python script command, or place a copy under
game/usermod/scripts/sfm/mainmenu/ and select it from the Scripts menu.
The menu helper falls back to sfmClipEditor.GetSelectedShots when the rig
API has no current shot. Select exactly one shot in the Clip Editor.
Use frame labels 2578 and 2874 for the peaches facial-flex comparison, and 609
for the blenderdebug floor comparison. Save each capture to a separate JSON.
The file contains model paths, controller values, flex weights, bone properties
and material override attributes. It also captures particle system identities,
visibility, emitting/simulating flags, speed, seed, local control-point properties
and ancestor transform properties. Any incomplete capture appears in errors.

Compare with saved DMX using the adjacent compare_sfm_capture.py tool:
python compare_sfm_capture.py --session SESSION.dmx --capture CAPTURE.json
    --source-shot-frame FRAME --output comparison.json
Pass all arguments on one command line. FRAME is explicitly a zero-based
frame within the shot, not a master-timeline frame or arbitrary frame label.
The result includes the corresponding Blender shot frame (FRAME + 1).
The comparison checks controller values and shot-camera identity/FOV. Particle
checks are reported separately under particle_comparison in the JSON and in
the console: flags, speed, seed and local control-point positions/orientations. A controller
match does not imply a particle match. Capture errors invalidate match claims.
Quaternion orientations are normalized and compared with equivalent signs.
Missing or zero-length orientations invalidate the particle input match.
Control-point scale is compared when either side provides it. If both omit
scale, the report lists that control point in uncompared_scales; no default
scale is invented. A value present on only one side prevents an input match.
Ancestor transforms and material values remain inspection-only.
This does not compare engine particle vertices, lighting queries, mesh
deformation or renderer equivalence. Saved-scene adapter checks cover Fireflies
system discovery and mismatch detection; live SFM execution and evaluated
frame values still require validation.
