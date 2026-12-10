# Camera Choreography, Physics & Zero-Bug Attachments (`CAMERA_AND_PHYSICS.md`)

## 1. Multi-Station Continuous Camera Architecture
Arrange acts side-by-side along the X axis on one long `Studio_Lab_Bench` (for example `X = -3.8, 0.0, +3.6, +7.2`). Instead of jarring hard cuts:
- Use **one continuous `Studio_Cam`** tracked via `TRACK_TO` (`TRACK_NEGATIVE_Z`, `UP_Y`) onto `Studio_Cam_Target`, with Depth of Field locked to `Studio_Cam_Target` (`f/2.8 to f/4.2`).
- Transition between acts using `kf_whip_pan()` over `8 to 12` frames so real motion blur (`shutter = 0.50`) glides smoothly from one station to the next.
- Keep **0% dead static holds**: every beat uses `kf_continuous_creep()` (gentle dolly, push-in, or subtle arc of `0.08 to 0.25 m`).
- Hide off-camera heavy stations (furred models, dense coils) outside their active frame ranges using `kf_hide_ranges()` (`CONSTANT` interpolation) so Cycles skips off-camera BVHs.

## 2. Mathematical Framing Verification (`verify_subject_framing`)
Vertical phone screens hide small subjects and cover the bottom ~24% with captions and TikTok/Reels/Shorts UI overlays. Before rendering any sequence, run `camera_framing.verify_subject_framing()` across every act start, midpoint, climax, and end frame:
- **Minimum readability size:** Hero bounding-box height `>= 6%` of frame height (`height_frac >= 0.06`, target `0.18 to 0.55` for main beats).
- **Safe vertical pocket:** Place the hero's visual center between `y = 0.36` and `y = 0.72` (measured from bottom `0.0` to top `1.0`). That leaves room below for centered captions (`y = 0.18..0.28`) and above for optional top-center watermarks (`y = 0.87`).
- **Zero edge clipping:** No hero face, limb, or prop edge may cross frame bounds unless intentionally cropped in an extreme macro shot.

## 3. Zero-Clipping Attachment & Physics Rules
1. **Mandatory `Child Of` Sockets (`attach_child_of`):**
   - Any object held in a hand, strapped to a body, mounted on a rotor, or resting on a moving platform must attach via `attach_child_of()`.
   - Never animate an attached prop's world location independently across frames. Spline interpolation will separate the prop from its anchor mid-motion.
2. **Real-World Center-of-Mass Pivots:**
   - When spinning an object (gyroscope, cat-toast paradox, tumbling coin), place the rotation Empty at the true geometric center of mass and verify clearance above `Z = 0.000` and inside any glass cylinder wall across all 360 degrees.
3. **Real Grounding (`normalize_imported_asset`):**
   - Imported Sketchfab/GLB/FBX meshes arrive at random scales and origins. Run `normalize_imported_asset()` on every import so the mesh height is in real meters and its lowest vertex sits at exact `Z = 0.000`.
4. **Gravity & Elastic Timing:**
   - Free-falling objects accelerate quadratically (`z(u) = z0 - 0.5 * g * t^2`), never linearly.
   - 2D-in-3D diagram callouts pop in with `kf_pop_scale()` (6-frame overshoot `1.10x` settling cleanly to `1.00x`).
   - Land visual reactions and diagram pops `0 to 3` frames before their trigger word in `audio/words_final.json`.
