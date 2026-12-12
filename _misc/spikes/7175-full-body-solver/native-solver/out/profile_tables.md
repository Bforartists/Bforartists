# repeat 1
## plain  N=30 joints, ndof=66, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=3600)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.428 | 8.472 | 5.330 | 73.6 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.268 | 0.318 | 0.252 | 3.5 % |
| read the rig | 0.379 | 0.428 | 0.393 | 5.4 % |
| write controls (Rig.write) | 1.104 | 1.259 | 1.080 | 14.9 % |
| Blender depsgraph update (vl.update) | 0.108 | 0.183 | 0.119 | 1.6 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.061 | 0.085 | 0.067 | 0.9 % |
| **total** | 7.362 | 10.559 | 7.242 | 100 % |
inner solve calls per step: mean 1.75, substeps mean 1.00, write rounds mean 1.00
### contact-hold frame (frame_set, Live on, frames that solve)  (n=372)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.156 | 9.660 | 5.648 | 24.6 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.410 | 0.554 | 0.477 | 2.1 % |
| read the rig | 8.090 | 13.907 | 8.752 | 38.2 % |
| write controls (Rig.write) | 3.095 | 4.578 | 3.422 | 14.9 % |
| Blender depsgraph update (vl.update) | 0.347 | 0.536 | 0.399 | 1.7 % |
| Blender frame_set evaluation without Live (baseline) | 0.117 | 0.119 | 0.117 | 0.5 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 4.133 | 6.552 | 4.100 | 17.9 % |
| **total** | 21.304 | 33.973 | 22.916 | 100 % |
inner solve calls per solved frame: mean 2.0; frames solved 372 of 486
## rigify  N=27 joints, ndof=57, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=3600)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 6.103 | 14.388 | 7.101 | 44.0 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.289 | 0.389 | 0.292 | 1.8 % |
| read the rig | 0.785 | 1.541 | 0.943 | 5.8 % |
| write controls (Rig.write) | 2.887 | 5.869 | 3.499 | 21.7 % |
| Blender depsgraph update (vl.update) | 2.866 | 6.162 | 3.377 | 20.9 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.802 | 1.037 | 0.925 | 5.7 % |
| **total** | 14.571 | 32.129 | 16.138 | 100 % |
inner solve calls per step: mean 1.75, substeps mean 1.00, write rounds mean 2.16
### contact-hold frame (frame_set, Live on, frames that solve)  (n=222)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.695 | 17.355 | 6.910 | 14.2 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.477 | 1.197 | 0.567 | 1.2 % |
| read the rig | 9.500 | 17.000 | 10.413 | 21.4 % |
| write controls (Rig.write) | 6.903 | 14.255 | 7.701 | 15.8 % |
| Blender depsgraph update (vl.update) | 7.302 | 16.624 | 8.140 | 16.7 % |
| Blender frame_set evaluation without Live (baseline) | 0.687 | 0.736 | 0.694 | 1.4 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 13.701 | 24.029 | 14.324 | 29.4 % |
| **total** | 43.431 | 88.399 | 48.750 | 100 % |
inner solve calls per solved frame: mean 2.4; frames solved 222 of 252
## tentacle  N=13 joints, ndof=39, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=2880)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 3.059 | 3.436 | 2.879 | 70.3 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.300 | 0.345 | 0.306 | 7.5 % |
| read the rig | 0.175 | 0.196 | 0.178 | 4.4 % |
| write controls (Rig.write) | 0.562 | 0.655 | 0.570 | 13.9 % |
| Blender depsgraph update (vl.update) | 0.093 | 0.146 | 0.099 | 2.4 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.057 | 0.076 | 0.060 | 1.5 % |
| **total** | 4.247 | 4.782 | 4.093 | 100 % |
inner solve calls per step: mean 1.97, substeps mean 1.00, write rounds mean 1.00
### contact-hold frame (frame_set, Live on, frames that solve)  (n=564)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.752 | 7.729 | 6.106 | 41.2 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.745 | 0.869 | 0.760 | 5.1 % |
| read the rig | 3.453 | 3.749 | 3.470 | 23.4 % |
| write controls (Rig.write) | 2.009 | 2.202 | 2.038 | 13.7 % |
| Blender depsgraph update (vl.update) | 0.291 | 0.414 | 0.311 | 2.1 % |
| Blender frame_set evaluation without Live (baseline) | 0.080 | 0.082 | 0.080 | 0.5 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 2.109 | 2.677 | 2.067 | 13.9 % |
| **total** | 14.626 | 16.558 | 14.831 | 100 % |
inner solve calls per solved frame: mean 4.0; frames solved 564 of 582
# repeat 2
## plain  N=30 joints, ndof=66, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=3600)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.466 | 8.609 | 5.434 | 73.3 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.274 | 0.350 | 0.266 | 3.6 % |
| read the rig | 0.382 | 0.456 | 0.396 | 5.3 % |
| write controls (Rig.write) | 1.120 | 1.342 | 1.101 | 14.9 % |
| Blender depsgraph update (vl.update) | 0.137 | 0.206 | 0.142 | 1.9 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.068 | 0.096 | 0.073 | 1.0 % |
| **total** | 7.465 | 10.872 | 7.411 | 100 % |
inner solve calls per step: mean 1.75, substeps mean 1.00, write rounds mean 1.00
### contact-hold frame (frame_set, Live on, frames that solve)  (n=372)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.168 | 6.628 | 5.303 | 24.5 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.435 | 0.527 | 0.450 | 2.1 % |
| read the rig | 8.147 | 8.812 | 8.053 | 37.2 % |
| write controls (Rig.write) | 3.153 | 3.675 | 3.241 | 15.0 % |
| Blender depsgraph update (vl.update) | 0.435 | 0.583 | 0.450 | 2.1 % |
| Blender frame_set evaluation without Live (baseline) | 0.119 | 0.176 | 0.129 | 0.6 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 3.916 | 5.332 | 4.025 | 18.6 % |
| **total** | 21.469 | 24.581 | 21.650 | 100 % |
inner solve calls per solved frame: mean 2.0; frames solved 372 of 486
## rigify  N=27 joints, ndof=57, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=3600)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 6.033 | 13.671 | 6.825 | 43.3 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.303 | 0.375 | 0.290 | 1.8 % |
| read the rig | 0.799 | 1.534 | 0.946 | 6.0 % |
| write controls (Rig.write) | 2.911 | 5.521 | 3.347 | 21.3 % |
| Blender depsgraph update (vl.update) | 3.147 | 5.969 | 3.459 | 22.0 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.829 | 0.991 | 0.877 | 5.6 % |
| **total** | 14.416 | 28.794 | 15.745 | 100 % |
inner solve calls per step: mean 1.75, substeps mean 1.00, write rounds mean 2.16
### contact-hold frame (frame_set, Live on, frames that solve)  (n=222)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.591 | 16.397 | 6.718 | 14.3 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.459 | 1.111 | 0.542 | 1.2 % |
| read the rig | 9.459 | 16.764 | 10.371 | 22.1 % |
| write controls (Rig.write) | 6.716 | 13.649 | 7.573 | 16.1 % |
| Blender depsgraph update (vl.update) | 6.520 | 13.527 | 7.301 | 15.5 % |
| Blender frame_set evaluation without Live (baseline) | 0.696 | 0.765 | 0.712 | 1.5 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 13.517 | 22.841 | 13.762 | 29.3 % |
| **total** | 42.025 | 81.704 | 46.980 | 100 % |
inner solve calls per solved frame: mean 2.4; frames solved 222 of 252
## tentacle  N=13 joints, ndof=39, single (OPENBLAS/OMP/MKL=1, bforartists -t 1)
### interactive drag step (Drag.move)  (n=2880)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 3.098 | 3.621 | 2.952 | 69.9 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.305 | 0.375 | 0.316 | 7.5 % |
| read the rig | 0.178 | 0.211 | 0.185 | 4.4 % |
| write controls (Rig.write) | 0.574 | 0.735 | 0.593 | 14.0 % |
| Blender depsgraph update (vl.update) | 0.105 | 0.162 | 0.110 | 2.6 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 0.061 | 0.083 | 0.065 | 1.5 % |
| **total** | 4.306 | 5.038 | 4.221 | 100 % |
inner solve calls per step: mean 1.97, substeps mean 1.00, write rounds mean 1.00
### contact-hold frame (frame_set, Live on, frames that solve)  (n=564)
| part | median ms | p95 ms | mean ms | share of mean |
|---|---|---|---|---|
| solver maths (PuppetSolver.solve, in-memory skeleton) | 5.978 | 7.967 | 6.256 | 40.4 % |
| staged solver bookkeeping (PuppetStaged.solve minus inner) | 0.779 | 0.934 | 0.798 | 5.2 % |
| read the rig | 3.534 | 3.918 | 3.592 | 23.2 % |
| write controls (Rig.write) | 2.068 | 2.411 | 2.118 | 13.7 % |
| Blender depsgraph update (vl.update) | 0.350 | 0.494 | 0.367 | 2.4 % |
| Blender frame_set evaluation without Live (baseline) | 0.081 | 0.084 | 0.082 | 0.5 % |
| other Python (session, handler, contact logic, drag bookkeeping) | 2.252 | 3.010 | 2.272 | 14.7 % |
| **total** | 15.216 | 17.536 | 15.485 | 100 % |
inner solve calls per solved frame: mean 4.0; frames solved 564 of 582
