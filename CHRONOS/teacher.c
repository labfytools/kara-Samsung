/* Private C17 interface for local conditional likelihood experiments.
 * Calls belong to one model on one thread. Scores use the complete unmasked
 * vocabulary, so forced prefix tokens cannot by themselves prove a match. */
#include "whisper.h"
#include <math.h>
#include <stdatomic.h>
#include <stddef.h>
#include <string.h>

static atomic_bool selected;
static void probe(enum ggml_log_level level, const char *msg, void *ignored) {
    (void)level; (void)ignored;
    const char *prefix = "whisper_backend_init_gpu: using Vulkan";
    if (strncmp(msg, prefix, strlen(prefix)) == 0) atomic_store(&selected, true);
}
void *teacher_open(const char *model) {
    if (!model) return NULL;
    struct whisper_context_params opt = whisper_context_default_params();
    opt.use_gpu = true;
    opt.flash_attn = false;
    atomic_store(&selected, false);
    whisper_log_set(probe, NULL);
    struct whisper_context *ctx = whisper_init_from_file_with_params(model,opt);
    if (ctx && !atomic_load(&selected)) { whisper_free(ctx); return NULL; }
    return ctx;
}
int teacher_audio(struct whisper_context *ctx, const float *pcm, int n) {
    if (!ctx || !pcm || n <= 0 || n > 30*16000) return -1;
    return whisper_pcm_to_mel(ctx,pcm,n,2) || whisper_encode(ctx,0,2);
}
int teacher_prefix(struct whisper_context *ctx, const char *language) {
    if (!ctx || !language) return -1;
    int lang=whisper_lang_id(language);
    if (lang < 0) return -1;
    whisper_token prefix[]={whisper_token_sot(ctx),whisper_token_lang(ctx,lang),
                            whisper_token_transcribe(ctx),whisper_token_not(ctx)};
    return whisper_decode(ctx,prefix,4,0,2);
}
/* The prefix call exposes four rows, later single-token calls expose one.
 * n_past is owned by the caller and restarts at 4 for each text hypothesis. */
int teacher_word(struct whisper_context *ctx, const char *piece, int past,
                 double *mean_logp, double *minimum) {
    if (!ctx || !piece || !mean_logp || !minimum || past<4) return -1;
    whisper_token tokens[64];
    int n=whisper_tokenize(ctx,piece,tokens,64), vocab=whisper_n_vocab(ctx);
    if (n<=0 || n>64 || past>whisper_n_text_ctx(ctx)-n) return -1;
    *mean_logp=0; *minimum=0;
    for (int i=0;i<n;++i) {
        int id=tokens[i];
        if (id<0 || id>=whisper_token_eot(ctx)) return -1;
        float *row=whisper_get_logits(ctx)+(past==4 && i==0 ? 3*(size_t)vocab : 0);
        float max=row[0]; double sum=0;
        for (int j=1;j<vocab;++j) if(row[j]>max)max=row[j];
        for (int j=0;j<vocab;++j) sum+=exp((double)row[j]-max);
        double lp=row[id]-max-log(sum);
        if (!isfinite(lp)) return -1;
        *mean_logp+=lp; if(lp<*minimum)*minimum=lp;
        if(whisper_decode(ctx,&tokens[i],1,past+i,2)!=0) return -1;
    }
    *mean_logp/=n;
    return n;
}
