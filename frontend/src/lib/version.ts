/**
 * OBEvolve's product version, shown in the footer (src/components/footer.tsx)
 * and the About page. Comes from the repo-root VERSION file at build time
 * (vite.config.ts), the same file the backend reads, so bump only that file.
 */
export const APP_VERSION: string = __APP_VERSION__
