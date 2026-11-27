/* Private C17 numeric kernel. Caller owns all contiguous arrays. On success
 * each finite end score belongs to one nonempty substring starting at starts[t].
 * No reference times or neighboring lyrics participate in the acoustic search. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
int phrase_search(const float *frames, int32_t count, int32_t classes,
                  const int32_t *tokens, int32_t length, int32_t limit,
                  float *scores, int32_t *starts) {
    if (!frames || !tokens || !scores || !starts || count<1 || count>20000 ||
        classes!=72 || length<1 || length>512 || limit<1 || limit>2000) return -1;
    for (int j=0;j<length;++j) if (tokens[j]<0 || tokens[j]>=71) return -1;
    const int states=2*length-1;
    float *old=malloc((size_t)states*sizeof(*old)), *next=malloc((size_t)states*sizeof(*next));
    int32_t *origin=malloc((size_t)states*sizeof(*origin)), *updated=malloc((size_t)states*sizeof(*updated));
    if (!old || !next || !origin || !updated) {
        free(old);free(next);free(origin);free(updated);return -2;
    }
    for (int j=0;j<states;j++) {old[j]=-INFINITY;origin[j]=0;}
    for (int32_t t=0;t<count;t++) {
        const float *frame=frames+(size_t)t*(size_t)classes;
        for (int j=0;j<states;j++) {
            float best= j==0 ? 0.0f : -INFINITY;
            int32_t begin=t;
            const int jump=(j>=2 && j%2==0 && tokens[j/2]!=tokens[j/2-1])?2:(j>0?1:0);
            for (int d=0;d<=jump;d++) {
                int k=j-d;
                if (t-origin[k]+1<=limit && old[k]>best) {best=old[k];begin=origin[k];}
            }
            int label=j%2 ? 71 : tokens[j/2];
            next[j]=best+frame[label]-0.02f;
            updated[j]=begin;
        }
        scores[t]=next[states-1]/(float)length;starts[t]=updated[states-1];
        float *swap=old;old=next;next=swap;
        int32_t *si=origin;origin=updated;updated=si;
    }
    free(old);free(next);free(origin);free(updated);return 0;
}
