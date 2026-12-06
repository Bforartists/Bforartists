# Part 1 reproduction check

Original reviewed numbers (from the brief) next to the numbers of the last full run of `run_all.ps1` in this folder (`results.json`, `RESULTS.md`).
Same build, headless, one rig update per step.

| quantity | original | rerun | note |
|---|---|---|---|
| rig bones / constraints / drivers | 706 / 533 / 198 | 706 / 533 / 198 | identical |
| rig update, no mesh (median) | about 2.5 ms | 2.62 ms | within 5% |
| rig update, 100k / 500k stand-in mesh | about 3.4 / 6.3 ms | 3.74 / 6.15 ms | +10% / -2%, noise level |
| solver M2 per step | 2.5 to 6.1 ms | 2.6 to 6.3 ms | within 5% |
| full step, no mesh, D1 / D3 / D5 | 6.0 / 5.8 / 8.2 ms | 5.8 / 5.9 / 7.9 ms | within 5% |
| full step, 100k mesh, D1 / D3 / D5 | 7.6 / 7.2 / 9.3 ms | 6.7 / 6.8 / 8.5 ms | 6% to 12% faster than the original |
| fixed cost per step with the 100k mesh | 4.4 ms | 3.6 ms | 18% lower; the fixed cost is the remainder of the step after the solver, so it is the least certain number; not explained beyond machine state |
| feet after write-back | within 0.07 mm | max 0.073 mm (D3) | same |
| dragged hand D1 | 0.19 mean / 0.37 max mm | 0.19 / 0.37 mm | same |
| worst joint | 0.001 mm | 0.0008 mm | same |
| D6 hysteresis | 44 mm | 43.8 mm | same weakness |
| D5 largest joint jump | 4.5 degrees | 4.54 degrees | same weakness |

One earlier complete run of the pipeline (made while other work was going on in the same session) gave a rig update of 3.7 to 4.4 ms (100k mesh 6.3 ms, 500k 11.8 ms), about 1.5 to 1.8 times slower; a rerun of only `a2_rig_cost.py` on a quiet machine gave 2.5 / 3.3 / 5.9 ms
(`a2_rerun.json`), and the final full run above matches the original. The rig-update timings are therefore sensitive to machine load, the solver timings (pure numpy on one thread) much less.

How the scripts were restored: see `CHANGELOG.md`.
