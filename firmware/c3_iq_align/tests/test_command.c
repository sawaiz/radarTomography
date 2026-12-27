/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define IQ_WORDS 16380u
#define PI 3.14159265358979323846264338327950288
static uint32_t IQ_BUFFER[IQ_WORDS];
typedef enum { GAIN_MANUAL, GAIN_HARDWARE } fake_gain_mode_t;
static fake_gain_mode_t gain_mode = GAIN_MANUAL;
static bool gain_applied = true;
static bool phase_armed;
static unsigned acquire_calls, phase_arms, phase_disarms, acquisitions;
static unsigned capture_rate;
static int64_t sawaiz_capture_start_us = 123456789ll;
static char response[512];
static char sent_text[512];
static unsigned send_calls;
static size_t sent_data_bytes;
static unsigned last_capture_samples;
static bool inject_clip;

static void reply(const char *text)
{
    snprintf(response, sizeof(response), "%s", text);
}

static void burst_phase_arm(void)
{
    phase_armed = true;
    ++phase_arms;
}

static void burst_phase_disarm(void)
{
    phase_armed = false;
    ++phase_disarms;
}

static uint32_t crc32_stub(uint32_t crc, const uint8_t *data, size_t size)
{
    (void)crc;
    (void)data;
    (void)size;
    return 0x12345678u;
}

static uint32_t encode(double i, double q_standard, unsigned gain)
{
    int ii = (int)llround(i);
    int qq = (int)llround(q_standard);
    if (ii > 511) ii = 511;
    if (ii < -512) ii = -512;
    if (qq > 511) qq = 511;
    if (qq < -512) qq = -512;
    return ((unsigned)ii & 0x3ffu) |
           (((unsigned)(-qq) & 0x3ffu) << 10) |
           ((gain & 0xffu) << 20);
}

static double rate_hz(unsigned rate)
{
    return rate == 0 ? 80e6 : rate == 1 ? 40e6 : 16e6;
}

static void fill_pilot(unsigned n, unsigned rate)
{
    double fs = rate_hz(rate);
    for (unsigned j = 0; j < n; ++j) {
        double t = (double)j / fs;
        double angle = 2.0 * PI * 501200.0 * t + 0.4;
        IQ_BUFFER[j] = encode(80.0 * cos(angle), 80.0 * sin(angle), 17);
    }
}

static bool send_bytes(const void *data, size_t size)
{
    if (send_calls == 0) {
        assert(size < sizeof(sent_text));
        memcpy(sent_text, data, size);
        sent_text[size] = '\0';
    } else {
        assert(send_calls == 1);
        assert(size == (size_t)last_capture_samples * sizeof(uint32_t));
        assert(memcmp(data, IQ_BUFFER, size) == 0);
        sent_data_bytes = size;
    }
    ++send_calls;
    return true;
}

static bool acquire_iq(unsigned n, unsigned rate, unsigned *elapsed_us)
{
    assert(phase_armed);
    ++acquire_calls;
    last_capture_samples = n;
    capture_rate = rate;
    fill_pilot(n, rate);
    if (inject_clip)
        IQ_BUFFER[4] = 0x1ffu | (0x1ffu << 10) | (17u << 20);
    *elapsed_us = rate == 0 ? 205u : rate == 1 ? 410u : 1024u;
    ++acquisitions;
    return true;
}

static uint32_t fake_rom_crc32_le(uint32_t crc, const uint8_t *data,
                                  size_t size)
{
    return crc32_stub(crc, data, size);
}
#define esp_rom_crc32_le fake_rom_crc32_le

#include "sawaiz_iqalign_command.h"

static bool run(const char *line)
{
    response[0] = '\0';
    sent_text[0] = '\0';
    send_calls = 0;
    sent_data_bytes = 0;
    char copy[160];
    snprintf(copy, sizeof(copy), "%s", line);
    return sawaiz_iqalign_command(copy);
}

int main(void)
{
    assert(run("IQALIGN?"));
    assert(strstr(response, "raw words follow"));
    assert(!run("IQALIGNX") && !run("CAP20 4096 0") && !run("IQALIGN"));

    const char *bad[] = {
        "IQALIGN 4096 0 500000",
        "IQALIGN 4096 0 500000 2413500000 junk",
        "IQALIGN 511 0 500000 2413500000",
        "IQALIGN 16381 0 500000 2413500000",
        "IQALIGN 4096 2 500000 2413500000",
        "IQALIGN 4096 0 0 2413500000",
        "IQALIGN 4096 0 90000 2413500000",
        "IQALIGN 4096 0 8000000 2413500000",
        "IQALIGN 4096 0 500000 0",
        "IQALIGN 4096 0 500000 500000",
    };
    for (unsigned j = 0; j < sizeof(bad) / sizeof(bad[0]); ++j) {
        assert(run(bad[j]));
        assert(!strncmp(response, "ERR iqalign_", 12));
        assert(send_calls == 0 && acquisitions == 0);
    }

    gain_mode = GAIN_HARDWARE;
    assert(run("IQALIGN 4096 0 500000 2413500000"));
    assert(!strcmp(response, "ERR iqalign_manual_gain\n"));
    assert(send_calls == 0 && acquisitions == 0);
    gain_mode = GAIN_MANUAL;

    gain_applied = false;
    assert(run("IQALIGN 4096 1 500000 2413500000"));
    assert(!strcmp(response, "ERR iqalign_manual_gain\n"));
    assert(send_calls == 0 && acquisitions == 0);
    gain_applied = true;

    phase_arms = phase_disarms = 0;
    assert(run("IQALIGN 4096 0 500000 2413500000"));
    assert(phase_arms == 1 && phase_disarms == 1 && !phase_armed);
    assert(acquire_calls == 1 && acquisitions == 1);
    assert(capture_rate == 0 && last_capture_samples == 4096);
    assert(send_calls == 2 && sent_data_bytes == 4096 * 4);
    assert(!strcmp(response, ""));

    unsigned n = 0, rate = 99, elapsed = 0, crc = 0;
    double phase = 0.0, freq = 0.0, rms = 0.0, ferr = 0.0, snr = 0.0;
    double ppm = 0.0;
    long long start = 0;
    int fields = sscanf(sent_text,
                        "IQALIGN %u %u %lf %lf %lf %lf %lf %lf %lld %u %x",
                        &n, &rate, &phase, &freq, &rms, &ferr, &snr, &ppm,
                        &start, &elapsed, &crc);
    assert(fields == 11);
    assert(n == 4096 && rate == 0 && start == 123456789ll);
    assert(elapsed == 205 && crc == 0x12345678u);
    assert(fabs(phase - 0.4) < 0.02);
    assert(fabs(freq - 1200.0) < 30.0);
    assert(rms >= 0.0 && ferr > 0.0 && snr > 20.0 && snr <= 300.0);
    assert(ppm < 0.0 && fabs(ppm) > 0.0);

    /* A clipped sample is rejected rather than silently returned as data. */
    inject_clip = true;
    assert(run("IQALIGN 4096 0 500000 2413500000"));
    inject_clip = false;
    assert(!strcmp(response, "ERR iqalign_ok_clipped\n"));
    assert(send_calls == 0);
    puts("PASS: IQALIGN parser, argument/gain guards, capture arming, raw "
         "payload, timestamp and metrics header");
    return 0;
}
