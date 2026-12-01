/* SPDX-License-Identifier: BSD-3-Clause */
/* Per-core shard of a fixed 64 KiB strong-scaling workload for gem5. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <gem5/m5ops.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    LINE_BYTES = 64,
    WORDS_PER_LINE = LINE_BYTES / sizeof(uint64_t),
    TOTAL_KIB = 64,
    TOTAL_LINES = TOTAL_KIB * 1024 / LINE_BYTES,
    STRIDE_LINES = 17,
};

static unsigned
parse_number(const char *text, int allow_zero)
{
    char *end = NULL;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    if (errno || end == text || *end != '\0' || text[0] == '-' ||
        value > UINT32_MAX || (!allow_zero && value == 0))
        return UINT32_MAX;
    return (unsigned)value;
}

static uint32_t
next_random(uint32_t *state)
{
    uint32_t value = *state;
    value ^= value << 13;
    value ^= value >> 17;
    value ^= value << 5;
    return *state = value;
}

static void
make_order(uint16_t *order, unsigned lines, const char *pattern,
           unsigned core_id)
{
    for (unsigned i = 0; i < lines; ++i)
        order[i] = (uint16_t)i;

    if (!strcmp(pattern, "strided")) {
        for (unsigned i = 0; i < lines; ++i)
            order[i] = (uint16_t)((i * STRIDE_LINES) % lines);
    } else if (!strcmp(pattern, "random")) {
        uint32_t state = UINT32_C(0x6d2b79f5) ^
                         (UINT32_C(0x9e3779b9) * (core_id + 1));
        if (state == 0)
            state = 1;
        for (unsigned i = lines - 1; i > 0; --i) {
            const unsigned j = next_random(&state) % (i + 1);
            const uint16_t temporary = order[i];
            order[i] = order[j];
            order[j] = temporary;
        }
    }
}

static uint64_t
read_region(const volatile uint64_t *data, const uint16_t *order,
            unsigned lines, unsigned passes)
{
    uint64_t checksum = 0;
    for (unsigned pass = 0; pass < passes; ++pass) {
        for (unsigned i = 0; i < lines; ++i) {
            const unsigned begin = order[i] * WORDS_PER_LINE;
            for (unsigned word = 0; word < WORDS_PER_LINE; ++word)
                checksum += data[begin + word];
        }
    }
    return checksum;
}

static void
wait_for_common_release(void)
{
    char flag = '0';
    do {
        flag = '0';
        (void)m5_read_file(&flag, 1, 0);
    } while (flag != '1');
}

int
main(int argc, char **argv)
{
    if (argc != 5) {
        fprintf(stderr,
                "usage: %s core_id core_count "
                "{sequential|strided|random} passes\n",
                argv[0]);
        return EXIT_FAILURE;
    }

    /* Zero is valid for core_id; core_count and passes must be positive. */
    const unsigned core_id = parse_number(argv[1], 1);
    const unsigned cores = parse_number(argv[2], 0);
    const unsigned passes = parse_number(argv[4], 0);
    const char *pattern = argv[3];

    if ((cores != 1 && cores != 2 && cores != 4) || core_id >= cores ||
        passes == UINT32_MAX ||
        (strcmp(pattern, "sequential") && strcmp(pattern, "strided") &&
         strcmp(pattern, "random")) ||
        TOTAL_LINES % cores != 0) {
        fprintf(stderr, "invalid core assignment, access pattern, or passes\n");
        return EXIT_FAILURE;
    }

    const unsigned lines = TOTAL_LINES / cores;
    const unsigned elements = lines * WORDS_PER_LINE;
    const uint64_t first_element = (uint64_t)core_id * elements;
    const size_t local_bytes = (size_t)elements * sizeof(uint64_t);
    char filename[32];
    const int filename_length =
        snprintf(filename, sizeof(filename), "core%u.bin", core_id);
    if (filename_length <= 0 || (size_t)filename_length >= sizeof(filename)) {
        fprintf(stderr, "failed to format worker filename\n");
        return EXIT_FAILURE;
    }
    uint16_t order[TOTAL_LINES];
    void *buffer = NULL;

    const int allocation_error = posix_memalign(&buffer, LINE_BYTES, local_bytes);
    if (allocation_error != 0) {
        fprintf(stderr, "posix_memalign: %s\n", strerror(allocation_error));
        return EXIT_FAILURE;
    }

    volatile uint64_t *data = buffer;
    for (unsigned i = 0; i < elements; ++i) {
        const uint64_t global_index = first_element + i;
        data[i] = global_index ^ UINT64_C(0x9e3779b97f4a7c15);
    }
    make_order(order, lines, pattern, core_id);

    /*
     * Every process emits WORKBEGIN, then polls the common host-side release
     * file. The handler resets statistics after the final WORKBEGIN and flips
     * that file, so no worker can start its ROI early.
     */
    m5_work_begin(0, core_id);
    wait_for_common_release();

    const uint64_t checksum = read_region(data, order, lines, passes);

    /*
     * Write only the checksum after the loop. The filename was prepared
     * before WORKBEGIN, so this is a single 8-byte pseudo-op; early workers
     * quiesce at WORKEND instead of printing or tearing down.
     */
    if (m5_write_file((void *)&checksum, sizeof(checksum), 0, filename) !=
        sizeof(checksum)) {
        fprintf(stderr, "failed to store worker checksum\n");
        return EXIT_FAILURE;
    }

    m5_work_end(0, core_id);
    m5_quiesce();
    return EXIT_SUCCESS;
}
