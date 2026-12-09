"""Exercise the running Docker Compose stack with a fresh local account."""

import json
import subprocess
import time
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

FRONTEND = "http://127.0.0.1:5500"
AUTH = "http://127.0.0.1:8001"
NOTIFICATION = "http://127.0.0.1:8002"
ORIGIN = "http://localhost:5500"

opener = build_opener(ProxyHandler({}))


def request(url, *, method=None, payload=None, headers=None, status=200):
    req = Request(
        url,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method,
    )
    with opener.open(req, timeout=5) as response:
        if response.status != status:
            raise RuntimeError(
                f"{url} returned HTTP {response.status}, expected {status}"
            )
        return response.headers, response.read()


def check(condition, description):
    if not condition:
        raise RuntimeError(description)
    print(f"PASS  {description}")


def main():
    for path, marker in {
        "/": b"signup-form",
        "/login.html": b"login-form",
        "/welcome.html": b"meeps.token",
        "/config.js": b"localhost:8001",
    }.items():
        _, body = request(FRONTEND + path)
        check(
            marker in body and b"socialapp" in body,
            f"Frontend serves {path} with socialapp branding",
        )

    _, readiness = request(AUTH + "/health/ready")
    check(json.loads(readiness)["status"] == "ready", "Auth can reach PostgreSQL")
    _, health = request(NOTIFICATION + "/health")
    check(
        json.loads(health)["provider"] == "console",
        "Notification uses the console sender",
    )

    signup = AUTH + "/api/v1/auth/signup"
    headers, _ = request(
        signup,
        method="OPTIONS",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    check(
        headers.get("Access-Control-Allow-Origin") == ORIGIN, "Browser CORS preflight"
    )

    username = "smoke" + uuid4().hex[:12]
    email = f"{username}@meepschat.live"
    password = uuid4().hex + "Aa1"
    _, body = request(
        signup,
        status=201,
        payload={
            "email": email,
            "username": username,
            "full_name": "Smoke Test",
            "password": password,
        },
    )
    registered = json.loads(body)
    check(registered["user"]["email"] == email, "Signup creates an account (201)")

    _, body = request(
        AUTH + "/api/v1/auth/login",
        payload={
            "identifier": username,
            "password": password,
        },
    )
    session = json.loads(body)
    check(session["user"] == registered["user"], "Login returns the same account (200)")

    token = session["token"]["access_token"]
    _, body = request(
        AUTH + "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    check(json.loads(body) == session["user"], "Bearer token resolves the user (200)")

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        logs = subprocess.check_output(
            [
                "docker",
                "compose",
                "logs",
                "--no-color",
                "--since",
                "1m",
                "notification",
            ],
            text=True,
            timeout=5,
        )
        if f"To:      {email}" in logs:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError(f"No welcome email in the Notification logs for {email}")

    print("PASS  Signup produced a welcome email in the Notification logs")


if __name__ == "__main__":
    main()
