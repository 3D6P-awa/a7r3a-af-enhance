/* af_conv_neon.c — int8 NEON conv2d (s8*s8 -> s32 accumulate) for A5-friendly detection.
 * Scalar fallback for desktop validation. Output int32; dequant (sc_w*sc_x) applied by caller.
 */
#include <stdint.h>
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

void conv2d_s8(const int8_t *in, const int8_t *w, int32_t *out,
               int C, int H, int W, int K, int k, int stride, int pad)
{
    int Ho = (H + 2*pad - k)/stride + 1, Wo = (W + 2*pad - k)/stride + 1;
    int KK = C*k*k;
    for (int ko = 0; ko < K; ko++) {
        const int8_t *wk = w + (long)ko*KK;
        for (int oy = 0; oy < Ho; oy++) for (int ox = 0; ox < Wo; ox++) {
            int32_t acc = 0;
#ifdef __ARM_NEON
            int32x4_t a0 = vdupq_n_s32(0), a1 = vdupq_n_s32(0);
            int i = 0;
            for (; i + 8 <= KK; i += 8) {
                /* gather 8 input taps (with pad bounds) into temp s8 */
                int8_t ti[8], tw[8];
                for (int j = 0; j < 8; j++) {
                    int idx = i + j;
                    int c = idx/(k*k), r = (idx%(k*k))/k, s = idx%k;
                    int iy = oy*stride + r - pad, ix = ox*stride + s - pad;
                    ti[j] = (iy<0||iy>=H||ix<0||ix>=W) ? 0 : in[((long)c*H+iy)*W+ix];
                    tw[j] = wk[idx];
                }
                int16x8_t vi = vmovl_s8(vld1_s8(ti));
                int16x8_t vw = vmovl_s8(vld1_s8(tw));
                a0 = vmlal_s16(a0, vget_low_s16(vi), vget_low_s16(vw));
                a1 = vmlal_s16(a1, vget_high_s16(vi), vget_high_s16(vw));
            }
            acc = vgetq_lane_s32(a0,0)+vgetq_lane_s32(a0,1)+vgetq_lane_s32(a0,2)+vgetq_lane_s32(a0,3)
                + vgetq_lane_s32(a1,0)+vgetq_lane_s32(a1,1)+vgetq_lane_s32(a1,2)+vgetq_lane_s32(a1,3);
            for (; i < KK; i++) {
                int c = i/(k*k), r = (i%(k*k))/k, s = i%k;
                int iy = oy*stride + r - pad, ix = ox*stride + s - pad;
                int8_t v = (iy<0||iy>=H||ix<0||ix>=W) ? 0 : in[((long)c*H+iy)*W+ix];
                acc += (int32_t)v * wk[i];
            }
#else
            for (int i = 0; i < KK; i++) {
                int c = i/(k*k), r = (i%(k*k))/k, s = i%k;
                int iy = oy*stride + r - pad, ix = ox*stride + s - pad;
                int8_t v = (iy<0||iy>=H||ix<0||ix>=W) ? 0 : in[((long)c*H+iy)*W+ix];
                acc += (int32_t)v * wk[i];
            }
#endif
            out[((long)ko*Ho+oy)*Wo+ox] = acc;
        }
    }
}
