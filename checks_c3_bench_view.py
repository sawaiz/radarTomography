"""Host check for the C3 bring-up gates, TX->RX->TX observer, and both viewers."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FW = ROOT / "firmware" / "c3_iq_align"
sys.path.insert(0, str(FW))

import pull_c3_bench as pull  # noqa: E402
import render_c3_captures as render  # noqa: E402
from validate_c3_session import score_report  # noqa: E402


def main() -> None:
    session = ROOT / "results" / "c3_bench" / "demo_preview"
    if not (session / "nodeA.raw").exists():
        pull.generate_demo_session(session)
    txrx = pull.write_txrx_observer(session)
    report = render.render([session], export_viewers=True)
    acceptance = json.loads((session / "acceptance.json").read_text())
    assert report["acceptance_pass"] is True
    assert acceptance["pass"] is True
    assert txrx["ok"] is True
    assert txrx["phase_error_deg"] <= 2.0
    rescored = score_report(report, txrx)
    assert rescored["pass"] is True
    for app in (ROOT / "apps/c3_desktop/index.html", ROOT / "apps/c3_vision/index.html"):
        text = app.read_text()
        parts = text.split("<!-- C3_SESSION -->")
        assert len(parts) >= 3
        embedded = json.loads(parts[1])
        assert embedded["acceptance"]["pass"] is True
        assert [n["label"] for n in embedded["nodes"]] == ["nodeA", "nodeB", "nodeC"]
        assert embedded["txrx"]["phase_error_deg"] <= 2.0
    print(
        "Passed: C3 demo gates, TX->RX->TX jump "
        f"{txrx['delta_phase_deg']:.3f} deg (error {txrx['phase_error_deg']} deg), "
        "desktop and Vision viewers refreshed."
    )


if __name__ == "__main__":
    main()
