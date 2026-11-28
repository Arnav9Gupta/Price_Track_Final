export const isPreviewMode = __PREVIEW_MODE__;
export const isLiveMode = __LIVE_MODE__;

/** Preview is only enabled for explicit Vite `preview` mode — never for `live` or production builds. */
export const previewActive = isPreviewMode && import.meta.env.PROD === false;