/* af_assist_ui.h — swappable UI + model-tier manager skeleton (pure RAM, no flash writes).
 * Builds on the native tab7 extension-menu + fb OSD draw + SD asset loading.
 * MIT. No Sony proprietary code.
 */
#ifndef AF_ASSIST_UI_H
#define AF_ASSIST_UI_H
#include <stdint.h>

/* Model tiers (see docs/AF识别辅助-公开研究日志.md §3-4). */
typedef enum {
    TIER_MAIN = 0,   /* hybrid-7class fp32@640 : bird+speed balance */
    TIER_ACC,        /* hybrid-7class wint8@640: bird accuracy      */
    TIER_FPS,        /* int8@320               : max fps, no bird   */
    TIER_COUNT
} af_tier_t;

/* Swappable UI theme assets loaded from SD/tmp_bt (icons/layout/palette). */
typedef struct {
    char path[128];
    uint32_t crc32;
} ui_assets_t;

typedef struct {
    af_tier_t tier;
    char model_path[128];   /* .onnx on SD/tmp_bt, hot-reloadable */
    ui_assets_t theme;
    int enabled;
    float last_conf;
    float fps;
} af_ui_state_t;

/* Render the "识别辅助" tab page into the OSD framebuffer (draw only, no flash). */
int ui_page_render(const af_ui_state_t *st, void *fb, int w, int h);

/* Load/swap theme assets at runtime; fallback to default on CRC mismatch. */
int ui_assets_load(ui_assets_t *out, const char *path);

/* Model manager: hot-swap tier/model without re-injection (ctrl-file trigger). */
int model_mgr_set_tier(af_ui_state_t *st, af_tier_t t);
int model_mgr_reload(af_ui_state_t *st, const char *onnx_path);

/* Control via /tmp_bt files: addon_open / addon_quit / tier_select. */
int ctrl_poll(af_ui_state_t *st);

#endif /* AF_ASSIST_UI_H */
