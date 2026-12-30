/* af_neon.c — NEON tiny-model detector for det_run (interim linear animal detector).
 * Weights: tiny_weights.h (numpy logistic, 64x64). NEON dot-product; scalar fallback.
 * Replace with trained CNN/NEON for species/eye accuracy. MIT, no Sony code.
 */
#include <stdint.h>
#include "tiny_weights.h"
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

typedef struct { int x, y, w, h; float conf; } af_box_t;

static float dot64(const float *a, const float *b)
{
#ifdef __ARM_NEON
    float32x4_t acc = vdupq_n_f32(0);
    for (int i = 0; i < 4096; i += 4)
        acc = vmlaq_f32(acc, vld1q_f32(a + i), vld1q_f32(b + i));
    float32x2_t s = vadd_f32(vget_low_f32(acc), vget_high_f32(acc));
    return vget_lane_f32(vpadd_f32(s, s), 0);
#else
    float s = 0; for (int i = 0; i < 4096; i++) s += a[i]*b[i]; return s;
#endif
}

/* frame: RGBA4444 top-down w*h. Build gray plane, slide 64x64 stride 32. */
int af_neon_detect(const uint16_t *frame, int w, int h, af_box_t *out)
{
    out->conf = 0;
    if (!frame || w < 64 || h < 64) return 0;
    static float gray[640*480];
    static float win[4096];
    for (int i = 0; i < w*h; i++) {
        unsigned v = frame[i];
        unsigned r = (v>>12)&15, g = (v>>8)&15, b = (v>>4)&15;
        gray[i] = (float)(r+g+b)/45.0f;
    }
    float best = 0; int bx=0, by=0;
    for (int y = 0; y + 64 <= h; y += 32) {
        for (int x = 0; x + 64 <= w; x += 32) {
            for (int j = 0; j < 64; j++)
                for (int i = 0; i < 64; i++)
                    win[j*64+i] = gray[(y+j)*w + (x+i)];
            float z = dot64(TW, win) + TB;
            float p = 1.0f/(1.0f+__builtin_expf(-z));
            if (p > best) { best = p; bx = x; by = y; }
        }
    }
    if (best < 0.5f) return 0;
    out->x = bx; out->y = by; out->w = 64; out->h = 64; out->conf = best;
    return 1;
}
