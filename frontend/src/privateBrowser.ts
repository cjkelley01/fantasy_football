// Presentation only. The server independently enforces every request.
export const privateBrowser = window.location.protocol === "https:" &&
  window.location.hostname.endsWith(".ts.net");
