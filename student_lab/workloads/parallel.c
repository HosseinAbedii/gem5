/* SPDX-License-Identifier: BSD-3-Clause
 * Each worker reduces a disjoint slice of the same logical array.
 * Threads share the array and join; processes each own one slice.
 */
#include <inttypes.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { MAX_WORKERS = 4, MAX_WORDS = 8192 };
static volatile uint64_t data[MAX_WORDS];

struct slice {
    unsigned begin, end, passes;
    uint64_t sum;
};

static void *reduce(void *arg)
{
    struct slice *s = arg;
    uint64_t sum = 0;
    for (unsigned pass = 0; pass < s->passes; ++pass)
        for (unsigned i = s->begin; i < s->end; ++i)
            sum += data[i];
    s->sum = sum;
    return NULL;
}

int main(int argc, char **argv)
{
    if (argc != 6) return 2;
    const unsigned n = atoi(argv[2]), rank = atoi(argv[3]);
    const unsigned words = atoi(argv[4]) * 128u, passes = atoi(argv[5]);
    const int threads = !strcmp(argv[1], "threads");
    if ((!threads && strcmp(argv[1], "processes")) || n < 1 || n > MAX_WORKERS ||
        rank >= n || !words || words > MAX_WORDS || !passes || passes > 32)
        return 2;

    struct slice parts[MAX_WORKERS];
    pthread_t workers[MAX_WORKERS];
    const unsigned first = threads ? 0 : rank, last = threads ? n : rank + 1;
    for (unsigned j = first; j < last; ++j) {
        parts[j] = (struct slice){words * j / n, words * (j + 1) / n, passes, 0};
        for (unsigned i = parts[j].begin; i < parts[j].end; ++i)
            data[i] = i + 1;
    }
    if (threads) {
        for (unsigned j = 1; j < n; ++j)
            if (pthread_create(&workers[j], NULL, reduce, &parts[j])) return 3;
    }
    reduce(&parts[first]);
    if (threads) {
        for (unsigned j = 1; j < n; ++j)
            if (pthread_join(workers[j], NULL)) return 4;
    }
    uint64_t sum = 0;
    for (unsigned j = first; j < last; ++j) sum += parts[j].sum;
    printf("parallel_bench rank=%u workers=%u sum=%" PRIu64 "\n", rank, n, sum);
    return 0;
}
