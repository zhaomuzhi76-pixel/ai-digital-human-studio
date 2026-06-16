const isDev = true;

export const logger = {
  info: (...args) => {
    if (isDev) console.log("[INFO]", ...args);
  },

  warn: (...args) => {
    if (isDev) console.warn("[WARN]", ...args);
  },

  error: (...args) => {
    if (isDev) console.error("[ERROR]", ...args);
  },

  api: (label, data) => {
    if (isDev) {
      console.group(`[API] ${label}`);
      console.log(data);
      console.groupEnd();
    }
  }
};
