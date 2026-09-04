/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_USER_SYSTEM_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
