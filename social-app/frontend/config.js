/**
 * Where the frontend looks for the auth service.
 * Local development hits the uvicorn dev server; anything else assumes the
 * API is published at api.<your-domain>.
 */
window.MEEPS_CONFIG = (function () {
  const host = window.location.hostname;

  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "";

  let authApi;

  if (isLocal) {
    authApi = "http://localhost:8001";
  } else if (host === "dev.meepschat.live") {
    authApi = "https://api-dev.meepschat.live";
  } else if (host === "meepschat.live" || host === "www.meepschat.live") {
    authApi = "https://api.meepschat.live";
  } else {
    throw new Error(`Unsupported frontend hostname: ${host}`);
  }

  return {
    APP_NAME: "socialapp",
    AUTH_API: authApi,
  };
})();
