/* SPDX-License-Identifier: GPL-3.0-or-later
 * ESP32-C3 rotation only. Short deadlines measured from callback entry.
 * Signed differences are valid for intervals shorter than half a wrap. */
#pragma once
#include <stdint.h>
#include <stdbool.h>

#define ROTATE_INTERVAL_US 30000
#define ROTATE_GUARD_US 20
#define ROTATE_LATE_US 150
#define ROTATE_MHZ CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ

static inline bool rotate_in_window(int32_t delta) {
    return delta >= -ROTATE_GUARD_US * ROTATE_MHZ && delta < ROTATE_LATE_US * ROTATE_MHZ;
}

/* Nominal delay after the marker, with room for MAC backoff and payload. */
typedef struct {
    unsigned divider, lead_us;
} rotate_rate_t;

static inline bool rotate_rate(unsigned msps, bool late, rotate_rate_t *plan) {
    if (late && msps!=80) return false;
    switch (msps) {
        case 16: *plan=(rotate_rate_t){6,400}; break;
        case 40: *plan=(rotate_rate_t){1,120}; break;
        case 80: *plan=(rotate_rate_t){0,late ? 16u : 32u}; break;
        default: return false;
    }
    return true;
}

#ifdef ESP_PLATFORM
#include "esp_cpu.h"
#if !CONFIG_IDF_TARGET_ESP32C3 || CONFIG_PM_ENABLE
#error "Cycle deadlines require fixed-frequency ESP32-C3"
#endif

typedef struct {
    int64_t us;
    uint32_t cycle;
} rotate_clock_t;

static inline rotate_clock_t rotate_stamp(void) {
    uint32_t cycle=esp_cpu_get_cycle_count();
    return (rotate_clock_t){.us=esp_timer_get_time(),.cycle=cycle};
}

/* PCCR can pause while the task sleeps. Re-anchor the cycle epoch
 * near launch using the continuously running microsecond timer. */
static void rotate_coarse(rotate_clock_t *base, unsigned delay_us) {
    int64_t deadline=base->us+delay_us;
    while (deadline-esp_timer_get_time()>2500) vTaskDelay(1);
    while (deadline-esp_timer_get_time()>ROTATE_GUARD_US/2) {}
    rotate_clock_t now=rotate_stamp();
    base->cycle=now.cycle+(uint32_t)(base->us-now.us)*ROTATE_MHZ;
}

/* Machine-mode C3 PCCR (the CSR used by esp_cpu_get_cycle_count).
 * No timer calls in the final loop. Bound the loop even if PCCR stops.
 * The early-clobber outputs cannot alias the deadline input. */
static inline __attribute__((always_inline)) bool rotate_spin(uint32_t target) {
    int32_t delta=(int32_t)(esp_cpu_get_cycle_count()-target);
    if (!rotate_in_window(delta)) return false;
    unsigned budget=ROTATE_GUARD_US*ROTATE_MHZ+1;
    __asm__ volatile(
        "1: csrr %0, 0x7e2\n"
        "   sub %0, %0, %2\n"
        "   bgez %0, 2f\n"
        "   addi %1, %1, -1\n"
        "   bnez %1, 1b\n"
        "2:\n"
        : "=&r"(delta), "+&r"(budget) : "r"(target) : "memory");
    return delta>=0 && delta<ROTATE_LATE_US*ROTATE_MHZ;
}

/* Leave interrupts enabled for TX. esp_now_send still has to contend for airtime. */
static bool IRAM_ATTR __attribute__((noinline)) rotate_tx_due(rotate_clock_t sent) {
    return esp_timer_get_time()-sent.us<ROTATE_INTERVAL_US+ROTATE_LATE_US &&
           rotate_spin(sent.cycle+ROTATE_INTERVAL_US*ROTATE_MHZ);
}

static rotate_clock_t snapshot_at;
static unsigned snapshot_late_us;
#endif
