# Try it: drop an arm on a character (#7178)

Start one window per case (PowerShell, from the work folder):

    cd <work>\7178_drop_part
    .\launch_user_window.ps1 -Backend opengl -Subject light
    .\launch_user_window.ps1 -Backend vulkan -Subject light
    .\launch_user_window.ps1 -Backend opengl -Subject heavy
    .\launch_user_window.ps1 -Backend vulkan -Subject heavy
    .\launch_user_window.ps1 -Backend opengl -Subject sculpt      (two arm sculpts; "Follow limb axis" is on)
    .\launch_user_window.ps1 -Backend opengl -Subject light -WithRig   (adds the arm rig; its socket sits at the left shoulder)

Add `-DryRun` to see what would start. The window has its own settings folder. It never touches other windows; close it yourself.
The log in `logs\` (`launch_user_<subject>.log`) is appended to by every start: search it for `DROP READY`, which also names the backend. With `-WithRig` a socket line comes first. The console shows `BFA_RIG drop invoked: event type=... value=...`: please copy this line.

The asset shelf is open at the bottom of the 3D View ("Arm" part, under Current File, and the same file as the library "Rig Parts"). The sidebar tab "Rig" has the options.

Things to try
1. Drag the arm from the shelf onto the left shoulder in the front view. Do three circles and lines follow the cursor?
2. Release. Do three sphere empties appear inside the arm (collection Rig Markers)?
3. Do the same from the back, the top, a 3/4 view and a low view. Note per view: did it land inside the mesh?
4. Press numpad 1, 3 and 7 (front, side, top: these are orthographic) and drop on purpose. This was the failing case in the first version (nothing was placed) and is now fixed; please check it.
5. Orbit to about 60 degrees from the front, toward the arm, and watch the wrist: the markers stay green but the wrist can be 5 cm or more off. Tell me how it looks to you.
6. Look at the markers from the side after each drop: elbow and wrist in the middle of the arm?
7. Drop on the right shoulder: does it make `arm.R` and point down the right arm?
8. Drop on a leg or the head. What happens (it keeps the arm shape, so it will look wrong)?
9. Drop off the mesh and release, and release over the shelf, the sidebar or the toolbar: nothing is placed and a message appears. (Earlier, a release over those regions placed the part on the mesh behind them; fixed.)
10. Press Esc or the right button mid-drag: nothing placed, cursor back to normal.
11. Click an asset once (no drag): does the preview follow the mouse until you click in the viewport?
12. Switch to Vulkan and repeat 1, 2 and 10.
13. Light biped with `-WithRig`: drag the arm over the left shoulder; does the blue ring appear and the root snap? Then try from the right side of the character: it should not snap to the far shoulder.
14. Heavy biped: same drops. Do the clothes change the result?
15. Sculpt file: it holds both meshes (3k and 198k vertices). Drop on each, also where one stands in front of the other: the part goes to the mesh you see first.

What to look at: the circles stay readable; green when sure, orange when doubtful (look along the arm to see orange); the cursor is a crosshair while dragging.

Known rough: no live check was done; the preview picture of the part is a simple drawing; Build does not exist; the template is a T-pose left arm and "inside the mesh" is not "at the joint" on A-posed bodies; "Follow limb axis" is for the sculpt arms, not for whole bodies; a view along the arm gives orange and a bad centre; the green flag does not catch the errors at 60 degrees.

Please send one note per view angle: did the arm land inside the mesh? On which backend?
