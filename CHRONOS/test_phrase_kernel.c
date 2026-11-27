/* Exercise the private C17 kernel through its actual ABI. No score or array
 * indexing is reconstructed from production logic in this fixture. */
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stddef.h>
int phrase_search(const float *, int32_t, int32_t, const int32_t *,
                  int32_t, int32_t, float *, int32_t *);

int main(void) {
    float grid[5][72] = {{0}}, scores[5];
    int32_t starts[5], labels[] = {0, 0}, invalid[] = {71};
    /* Identical successive labels require a separating blank under CTC. */
    assert(phrase_search(grid[0], 5, 72, labels, 2, 5, scores, starts) == 0);
    assert(!isfinite(scores[0]) && !isfinite(scores[1]));
    assert(isfinite(scores[2]) && starts[2] == 0);
    assert(phrase_search(grid[0], 5, 72, labels, 2, 2, scores, starts) == 0);
    for (int t = 0; t < 5; ++t) assert(!isfinite(scores[t]));
    assert(phrase_search(NULL, 5, 72, labels, 2, 5, scores, starts) == -1);
    assert(phrase_search(grid[0], 5, 72, invalid, 1, 5, scores, starts) == -1);
    assert(phrase_search(grid[0], 5, 71, labels, 2, 5, scores, starts) == -1);
    return 0;
}
