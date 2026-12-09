/**
 * Where the frontend looks for the auth service.
 * Local development hits the uvicorn dev server; anything else assumes the
 * API is published at api.<your-domain>.
 */
window.MEEPS_CONFIG = (function () {
  const host = window.location.hostname;
  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "";

  return {
    APP_NAME: "socialapp",
    AUTH_API: isLocal ? "http://localhost:8001" : "https://api.meepschat.live",
  };
})();
