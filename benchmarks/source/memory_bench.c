/* SPDX-License-Identifier: BSD-3-Clause */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static int
parse_positive(const char *text, uint64_t *value)
{
    char *end = NULL;
    unsigned long long parsed;

    errno = 0;
    parsed = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || parsed == 0 ||
        text[0] == '-') {
        return -1;
    }
    *value = (uint64_t)parsed;
    return 0;
}

int
main(int argc, char **argv)
{
    const int use_kib = argc > 1 && strcmp(argv[1], "--kib") == 0;
    const int size_arg = use_kib ? 2 : 1;
    const uint64_t bytes_per_unit = use_kib ? UINT64_C(1024) :
                                             UINT64_C(1024) * UINT64_C(1024);
    uint64_t size = 2;
    uint64_t passes = 3;
    uint64_t words;
    uint64_t pass;
    uint64_t index;
    uint64_t checksum = 0;
    volatile uint64_t *data;
    struct timespec start;
    struct timespec finish;

    if ((use_kib && argc <= size_arg) || argc > size_arg + 2 ||
        (argc > size_arg && parse_positive(argv[size_arg], &size) != 0) ||
        (argc > size_arg + 1 &&
         parse_positive(argv[size_arg + 1], &passes) != 0)) {
        fprintf(stderr, "usage: %s [working-set-MiB [passes]]\n"
                        "       %s --kib working-set-KiB [passes]\n",
                argv[0], argv[0]);
        return EXIT_FAILURE;
    }
    if (size > (uint64_t)SIZE_MAX / bytes_per_unit) {
        fprintf(stderr, "working set is too large\n");
        return EXIT_FAILURE;
    }

    words = size * bytes_per_unit / sizeof(*data);
    data = calloc((size_t)words, sizeof(*data));
    if (data == NULL) {
        perror("calloc");
        return EXIT_FAILURE;
    }

    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
        perror("clock_gettime");
        free((void *)data);
        return EXIT_FAILURE;
    }
    for (index = 0; index < words; ++index) {
        data[index] = index ^ UINT64_C(0x9e3779b97f4a7c15);
    }
    for (pass = 0; pass < passes; ++pass) {
        for (index = 0; index < words; ++index) {
            checksum += data[index];
        }
    }
    if (clock_gettime(CLOCK_MONOTONIC, &finish) != 0) {
        perror("clock_gettime");
        free((void *)data);
        return EXIT_FAILURE;
    }

    {
        uint64_t start_ns = (uint64_t)start.tv_sec * UINT64_C(1000000000) +
                            (uint64_t)start.tv_nsec;
        uint64_t finish_ns =
            (uint64_t)finish.tv_sec * UINT64_C(1000000000) +
            (uint64_t)finish.tv_nsec;

        printf("memory_bench %s=%" PRIu64 " passes=%" PRIu64
               " checksum=%" PRIu64 " elapsed_ns=%" PRIu64 "\n",
               use_kib ? "kib" : "mib", size, passes, checksum,
               finish_ns - start_ns);
    }
    free((void *)data);
    return EXIT_SUCCESS;
}
