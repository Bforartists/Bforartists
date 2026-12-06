**Write order experiment** (ankle 69 deg, new weights, so the solver is the same in every row). Worst deform-joint error against the solver pose, mm (max over 300 steps), then mean on the mesh (mm), rig updates per step.

| rig | write rule | D1 joint max | D1 mesh max | D3 joint max | D3 mesh max | D5 joint max | D5 mesh max | updates/step | ms/step (D1) |
|---|---|---|---|---|---|---|---|---|---|
| Rigify human | spike (bone-parent order; one rewrite if stale; rig's own residual passes) | 1.47 | 33.9 | 7.20 | 7.7 | 4.66 | 6.5 | 2.00 | 12.3 |
| Rigify human | dependency order, same passes as spike | 3.24 | 33.9 | 6.27 | 6.4 | 6.21 | 7.0 | 1.00 | 10.7 |
| Rigify human | dependency order, 1 pass | 3.24 | 33.9 | 6.27 | 6.4 | 6.21 | 7.0 | 1.00 | 10.4 |
| Rigify human | dependency order, 2 passes | 1.47 | 33.9 | 7.20 | 7.7 | 4.66 | 6.5 | 2.00 | 14.8 |
| Rigify human | dependency order, 3 passes | 0.11 | 33.9 | 0.76 | 2.9 | 0.48 | 6.5 | 3.00 | 20.1 |
| Rigify human | dependency order, repeat until frames agree (rule) | 0.00 | 33.9 | 0.00 | 2.9 | 0.00 | 6.5 | 3.99 | 24.8 |
| Body Mechanics Jack | spike (bone-parent order; one rewrite if stale; rig's own residual passes) | 0.01 | 15.4 | 0.01 | 1.2 | 0.01 | 3.3 | 3.00 | 13.4 |
| Body Mechanics Jack | dependency order, same passes as spike | 81.20 | 89.0 | 5.81 | 7.2 | 42.87 | 43.5 | 1.00 | 7.4 |
| Body Mechanics Jack | dependency order, 1 pass | 81.20 | 89.0 | 5.81 | 7.2 | 42.87 | 43.5 | 1.00 | 7.4 |
| Body Mechanics Jack | dependency order, 2 passes | 1.94 | 15.4 | 2.19 | 5.1 | 2.32 | 5.5 | 2.00 | 10.5 |
| Body Mechanics Jack | dependency order, 3 passes | 0.01 | 15.4 | 0.01 | 1.2 | 0.01 | 3.3 | 3.00 | 13.8 |
| Body Mechanics Jack | dependency order, repeat until frames agree (rule) | 0.01 | 15.4 | 0.01 | 1.0 | 0.01 | 3.3 | 5.33 | 21.3 |
| Body Mechanics Jill | spike (bone-parent order; one rewrite if stale; rig's own residual passes) | 0.00 | 16.5 | 0.00 | 3.9 | 0.00 | 5.9 | 3.00 | 13.3 |
| Body Mechanics Jill | dependency order, same passes as spike | 112.83 | 124.1 | 5.82 | 5.9 | 53.25 | 55.6 | 1.00 | 7.2 |
| Body Mechanics Jill | dependency order, 1 pass | 112.83 | 124.1 | 5.82 | 5.9 | 53.25 | 55.6 | 1.00 | 7.1 |
| Body Mechanics Jill | dependency order, 2 passes | 1.92 | 16.5 | 1.66 | 4.0 | 2.75 | 6.5 | 2.00 | 10.6 |
| Body Mechanics Jill | dependency order, 3 passes | 0.00 | 16.5 | 0.00 | 3.9 | 0.00 | 5.9 | 3.00 | 13.5 |
| Body Mechanics Jill | dependency order, repeat until frames agree (rule) | 0.00 | 16.5 | 0.00 | 3.9 | 0.00 | 5.9 | 5.43 | 21.8 |