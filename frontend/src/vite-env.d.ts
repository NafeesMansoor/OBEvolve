/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_INSTITUTION_SLUG?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

/** Product version from the repo-root VERSION file (see vite.config.ts). */
declare const __APP_VERSION__: string
