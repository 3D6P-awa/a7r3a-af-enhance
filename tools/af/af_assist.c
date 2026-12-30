/* af_assist.c — AP-side AI-recognition AF assist (pure RAM skeleton).
 * det_worker: capture frame -> detector -> box ; af_driver: box -> AF-area ObjMsg ; osd: draw box.
 * NOTE: detector is a placeholder for a NEON tiny model; x/y offsets in the 0x969f
 * 33B struct are PROVISIONAL and locked by runtime self-calibration (af_calibrate).
 * fb PA is A7R3 placeholder; R3A display PA must be verified at runtime.
 * MIT, no Sony code.
 */
#include <stdint.h>
#include <stddef.h>

/* libObj runtime offsets (R3A rebased). PLT are ARM -> call via blx trampoline. */
#define OBJ_BASE_OFF      0x00000000u /* resolved at init from /proc/self/maps */
#define PLT_OBJMSG_CTOR   0x000ff7b8u
#define PLT_ADDPARAM      0x00101540u
#define PLT_PARAMSTD_U3   0x001002ecu
#define AF_AREA_CATE      0x3100u
#define AF_AREA_MID       0x75afu
#define PARAM_AREA_STRUCT 0x969fu   /* 33B */
#define PARAM_AREA_U3     0x9a54u
/* PROVISIONAL x/y byte offsets inside 33B struct (locked by af_calibrate). */
#define AREA_X_OFF        8u
#define AREA_Y_OFF        12u

typedef struct { int x, y, w, h; float conf; } af_box_t;

static uint32_t g_obj_base;
static int g_enabled;
static af_box_t g_last;

/* NEON tiny-model detector (af_neon.c). Interim linear weights overfit center
 * crops; replace with trained CNN for full-frame species/eye accuracy. */
extern int af_neon_detect(const uint16_t *frame, int w, int h, af_box_t *out);
static int det_run(const uint16_t *frame, int w, int h, af_box_t *out)
{
    return af_neon_detect(frame, w, h, out);
}

/* build + send AF-area ObjMsg pointing at box center. */
static void af_driver(const af_box_t *b)
{
    uint8_t area[33];
    for (unsigned i = 0; i < sizeof area; i++) area[i] = 0;
    uint16_t cx = (uint16_t)(b->x + b->w/2);
    uint16_t cy = (uint16_t)(b->y + b->h/2);
    area[AREA_X_OFF]   = (uint8_t)(cx & 0xff);
    area[AREA_X_OFF+1] = (uint8_t)(cx >> 8);
    area[AREA_Y_OFF]   = (uint8_t)(cy & 0xff);
    area[AREA_Y_OFF+1] = (uint8_t)(cy >> 8);

    void *ctor   = (void*)(g_obj_base + PLT_OBJMSG_CTOR);
    void *addp   = (void*)(g_obj_base + PLT_ADDPARAM);
    /* ObjMsg ctor(cate, mid) then AddParam(msg, id, buf). ARM PLT: use blx. */
    void *msg = ((void*(*)(uint32_t,uint32_t))ctor)(AF_AREA_CATE, AF_AREA_MID);
    ((void(*)(void*,uint32_t,void*))addp)(msg, PARAM_AREA_STRUCT, area);
}

/* runtime self-calibration: sweep x/y offsets, observe native AF box via fb,
 * lock the offset pair that moves the native reticle to the commanded point. */
int af_calibrate(void)
{
    /* placeholder: implement fb readback sweep; returns locked offsets or -1 */
    return -1;
}

void af_assist_set_base(uint32_t base) { g_obj_base = base; }
void af_assist_enable(int on) { g_enabled = on; }

void af_assist_tick(const uint16_t *frame, int w, int h)
{
    if (!g_enabled) return;
    af_box_t b;
    if (det_run(frame, w, h, &b) && b.conf > 0.5f) {
        g_last = b;
        af_driver(&b);
    }
}
