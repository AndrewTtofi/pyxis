"""The local Alertmanager receiver: logs each alert it is sent as one line (docs/monitoring.md).

Standard library only. Listens on :9099 inside the compose network (no host port).
"""

import json
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - http.server's naming
        length = min(int(self.headers.get("Content-Length") or 0), MAX_BODY)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self.send_response(400)
            self.end_headers()
            return
        now = datetime.now(UTC).isoformat(timespec="seconds")
        for alert in payload.get("alerts", []):
            labels = alert.get("labels", {})
            print(
                json.dumps(
                    {
                        "at": now,
                        "status": alert.get("status"),
                        "alert": labels.get("alertname"),
                        "severity": labels.get("severity"),
                        "summary": alert.get("annotations", {}).get("summary"),
                        "labels": labels,
                        "startsAt": alert.get("startsAt"),
                    }
                ),
                flush=True,
            )
        self.send_response(200)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def log_message(self, format: str, *args: object) -> None:  # quiet access log
        return


if __name__ == "__main__":
    print("alert-logger listening on :9099", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 9099), Handler).serve_forever()
