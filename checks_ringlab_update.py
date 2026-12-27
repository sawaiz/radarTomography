"""Check the archived RingLab update, phase-kit provenance and A17 links."""
import hashlib
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "docs/references/ringlab-update-2026-12-27"
ZIP = ARCHIVE / "RingLab-update.zip"
NOTE = ROOT / "docs/hex64/A17-ringlab-iq-software-backlog.md"

ZIP_SHA256 = "963386b84eff09f0efc352bdc3dd0cfb5a67dee7c32a6686eca4c951d859ed65"
FILES = {
    "conversation.md":
        "b70d4e43d1c43bbafac63abc3b1234a929d4ca97ff36cea40770c923fdabdc64",
    "phase-kit/README.md":
        "47d4aeb2bfc519413017332d3ef78d5e7980171e19e67d212074d7ec29d7a610",
    "phase-kit/base.txt":
        "023ae4066da271f0f0519bcb58d6d581f2fff99f2c412b2672990a2b75e1ca4f",
    "phase-kit/bench.py":
        "4d06fefd7af473e6f0153d8b03b5a6aa2c2bcb0cf7148a24795c8621e2a1d7cc",
    "phase-kit/phase.patch":
        "19b0b89faf99825f91fba7ff056e7466e08901ccbb33a895a70138a956ed6c3a",
    "phase-kit/test.c":
        "32ce16559757475aa6130c1f54995c417568368d58a6ac2b95f2710f340d758e",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert hashlib.sha256(ZIP.read_bytes()).hexdigest() == ZIP_SHA256
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None
        files = {i.filename for i in z.infolist() if not i.is_dir()}
        assert files == set(FILES)
        for name, expected in FILES.items():
            raw = z.read(name)
            assert sha256(raw) == expected, name
            extracted = ARCHIVE / name
            assert extracted.exists(), name
            assert extracted.read_bytes() == raw, name
            assert sha256(extracted.read_bytes()) == expected, name

    # The module byte hashes are the apply target, not SAWAIZ source files.
    base = (ARCHIVE / "phase-kit/base.txt").read_text()
    for relative, blob in (
        ("main/CMakeLists.txt", "bb8201081c720c2840d328a7dd7849e25a3ae992"),
        ("main/common/rx_recalibration.c", "5704d17c1cea3ae025535d6346e8b0578215f811"),
        ("main/families/c5_c6_c61/receiver.c",
         "fbe08145c6c8c749ae7d7c9f43701149b6c478d2"),
    ):
        assert f"{blob}\t{relative}" in base
    patch = (ARCHIVE / "phase-kit/phase.patch").read_text()
    assert "RINGLAB_C5_PHASE" in patch
    # Modes are parsed from one string in the header, not from separate commands.
    assert '"PHASE FULL"' in patch and '"PHASE HOLD"' in patch
    assert 'ringlab_command("PHASE HOLD' in (ARCHIVE / "phase-kit/test.c").read_text()
    assert "Host tests passed" in (ARCHIVE / "phase-kit/README.md").read_text()
    assert "Firmware compilation and physical tests are outstanding" in (
        ARCHIVE / "phase-kit/README.md"
    ).read_text()

    # The note must retain the qualification of the new capability and the
    # distinction between carrier-phase precision and image resolution.
    note = NOTE.read_text()
    for phrase in (
        "up to **80 MS/s**",
        "**undocumented capture engine**",
        "not ordinary Wi-Fi CSI",
        "TX→RX→TX",
        "16,383 words",
        "Host tests passed",
        "Random PLL resets",
        "not imaging resolution",
        "RingLab's 64-node ring",
        "48 virtual positions",
        "192 virtual positions",
    ):
        assert phrase in note, phrase
    assert "simultaneous RX/TX" in note
    assert "no arbitrary TX" in note
    assert "not been applied, compiled or run" in note

    # Check local Markdown targets, the archive note and its table shape.
    for target in re.findall(r"\]\(([^)]+)\)", note):
        if target.startswith(("http:", "https:", "#", "mailto:")):
            continue
        path = target.split("#")[0]
        if path:
            assert (NOTE.parent / path).exists(), target
    lines = note.splitlines()
    for number, line in enumerate(lines, 1):
        if number >= 2 and line.startswith("|") and lines[number - 2].startswith("|"):
            assert line.count("|") == lines[number - 2].count("|"), number

    print("Passed: RingLab update archive hashes, unchanged phase-kit, A17 "
          "capability qualifications, backlog boundaries and links.")


if __name__ == "__main__":
    main()
