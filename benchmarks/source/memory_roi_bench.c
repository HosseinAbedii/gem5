/* SPDX-License-Identifier: BSD-3-Clause */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <gem5/m5ops.h>
#include <inttypes.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { LINE_BYTES = 64, WORDS_PER_LINE = LINE_BYTES / sizeof(uint64_t),
       MAX_LINES = 64 * 1024 / LINE_BYTES, STRIDE_LINES = 17 };

static unsigned long
positive_number(const char *text)
{
    char *end;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    return errno || end == text || *end || text[0] == '-' ? 0 : value;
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
make_order(uint16_t *order, unsigned lines, const char *pattern)
{
    const int strided = !strcmp(pattern, "strided");
    for (unsigned i = 0; i < lines; ++i) {
        order[i] = strided ? (i * STRIDE_LINES) % lines : i;
    }
    if (!strcmp(pattern, "random")) {
        uint32_t state = UINT32_C(0x6d2b79f5);
        for (unsigned i = lines - 1; i > 0; --i) {
            const unsigned j = next_random(&state) % (i + 1);
            const uint16_t temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }
    }
}

static uint64_t __attribute__((noinline))
read_region(const volatile uint64_t *data, const uint16_t *order,
            unsigned lines, unsigned passes)
{
    uint64_t checksum = 0;
    for (unsigned pass = 0; pass < passes; ++pass) {
        for (unsigned i = 0; i < lines; ++i) {
            const unsigned begin = order[i] * WORDS_PER_LINE;
            for (unsigned word = 0; word < WORDS_PER_LINE; ++word) {
                checksum += data[begin + word];
            }
        }
    }
    return checksum;
}

int
main(int argc, char **argv)
{
    if (argc != 5 || strcmp(argv[1], "--kib") != 0) {
        fprintf(stderr, "usage: %s --kib {8|24|64} passes {sequential|strided|random}\n",
                argv[0]);
        return EXIT_FAILURE;
    }
    const unsigned long kib = positive_number(argv[2]);
    const unsigned long passes = positive_number(argv[3]);
    const char *pattern = argv[4];
    if ((kib != 8 && kib != 24 && kib != 64) || passes == 0 || passes > UINT_MAX ||
        (strcmp(pattern, "sequential") && strcmp(pattern, "strided") &&
         strcmp(pattern, "random"))) {
        fprintf(stderr, "invalid size, pass count or access pattern\n");
        return EXIT_FAILURE;
    }

    const unsigned lines = kib * 1024 / LINE_BYTES;
    uint16_t order[MAX_LINES];
    void *buffer = NULL;
    int error = posix_memalign(&buffer, LINE_BYTES, kib * 1024);
    if (error) {
        fprintf(stderr, "posix_memalign: %s\n", strerror(error));
        return EXIT_FAILURE;
    }
    volatile uint64_t *data = buffer;
    for (unsigned i = 0; i < lines * WORDS_PER_LINE; ++i) {
        data[i] = i ^ UINT64_C(0x9e3779b97f4a7c15);
    }
    make_order(order, lines, pattern);

    m5_reset_stats(0, 0);
    const uint64_t checksum = read_region(data, order, lines, passes);
    m5_dump_stats(0, 0);

    printf("roi_memory_bench kib=%lu passes=%lu pattern=%s reads=%" PRIu64
           " checksum=%" PRIu64 "\n",
           kib, passes, pattern, (uint64_t)lines * WORDS_PER_LINE * passes,
           checksum);
    free(buffer);
    return EXIT_SUCCESS;
}
