# C3 three-board bench preview

`demo_preview/` is synthetic data written by the USB pull tool so the renderer can be checked before the boards arrive. `report.json` records `"source": "SIMULATED DEMO DATA"`. It is not a measurement.

Regenerate or render a real session with:

```sh
.venv/bin/python firmware/c3_iq_align/pull_c3_bench.py --list-ports
.venv/bin/python firmware/c3_iq_align/render_c3_captures.py results/c3_bench/demo_preview
```

The host timing model and its limits are in [A23](../../docs/hex64/A23-design-review-2026-12-29.md).

`acceptance.json` is the bring-up score for this folder. `txrx_observer.json` is a planted 37° carrier jump measured by the C estimator. The same payload is shown in [the desktop viewer](../../apps/c3_desktop/index.html) and [the Vision Pro viewer](../../apps/c3_vision/index.html).
