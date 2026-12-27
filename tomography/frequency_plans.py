"""Realistic WiFi CSI frequency plans for the A1b single-layer testbed.

Native WiFi uses channelised 20 MHz (HT20) or 40 MHz (HT40) observations.
The measured OFDM tone grids are the 56-tone HT20 and 114-tone HT40 grids;
each channel still needs its own calibration.
"""
import numpy as np


def ht20_tones(center_ghz: float):
    """56 HT20 measured tones, spacing 312.5 kHz, offsets +/- (1..28)."""
    offsets = np.r_[
        np.arange(-28, 0) * 0.0003125,
        np.arange(1, 29) * 0.0003125,
    ]
    return center_ghz + offsets


def ht40_tones(center_ghz: float):
    """114 HT40 measured tones, offsets +/- (2..58) x 312.5 kHz."""
    offsets = np.r_[
        np.arange(-58, -1) * 0.0003125,
        np.arange(2, 59) * 0.0003125,
    ]
    return center_ghz + offsets


def _plan(name, centers, tone_func, channels):
    all_tones = np.concatenate([tone_func(c) for c in centers])
    unique = np.unique(all_tones)
    return {
        "name": name,
        "channels": channels,
        "n_channel_captures": len(channels),
        "raw_tone_measurements": int(len(all_tones)),
        "n_tones_unique": int(len(unique)),
        "frequencies_ghz": unique,
        "channels_ghz": np.asarray(channels, float),
    }


def make_frequency_plans():
    """Return the ideal and WiFi-plan tone grids (all frequencies in GHz)."""
    plans = {}
    ideal = np.arange(2.400, 2.48001, 0.001)
    plans["ideal81"] = {
        "name": "ideal81 (81 x 1 MHz)",
        "channels": [],
        "n_channel_captures": 1,
        "raw_tone_measurements": int(len(ideal)),
        "n_tones_unique": int(len(ideal)),
        "frequencies_ghz": ideal,
        "channels_ghz": np.asarray([], float),
        "native_wifi": False,
        "note": "synthetic ideal; not a native WiFi CSI mode",
    }
    plans["ht20_1ch"] = _plan(
        "HT20 1 ch (channel 7, 2.442 GHz)",
        [2.442], ht20_tones, [2.442],
    )
    plans["ht20_4ch"] = _plan(
        "HT20 4 ch (1, 5, 9, 13)",
        [2.412, 2.432, 2.452, 2.472], ht20_tones,
        [2.412, 2.432, 2.452, 2.472],
    )
    plans["ht40_1ch"] = _plan(
        "HT40 1 ch (2.442 GHz bond centre)",
        [2.442], ht40_tones, [2.442],
    )
    plans["ht40_3ch"] = _plan(
        "HT40 3 ch (2.422/2.442/2.462 GHz centres)",
        [2.422, 2.442, 2.462], ht40_tones,
        [2.422, 2.442, 2.462],
    )
    for p in plans.values():
        p["bandwidth_ghz"] = float(p["frequencies_ghz"].max() - p["frequencies_ghz"].min())
        p.setdefault("native_wifi", True)
    return plans


def timing_for_layer(plan, nodes=48, slot_rates=(100.0, 500.0), capture_polarizations=1):
    """Rough 48-node one-layer frame times using the A8 slot-rate envelope."""
    n_channels = plan["n_channel_captures"]
    return {
        "n_tx_slots_per_channel": nodes,
        "channel_captures": n_channels,
        "polarizations": capture_polarizations,
        "total_tx_slots": nodes * n_channels * capture_polarizations,
        "frame_seconds_at_slot_rates": {
            str(int(rate)): (nodes * n_channels * capture_polarizations) / rate
            for rate in slot_rates
        },
    }
