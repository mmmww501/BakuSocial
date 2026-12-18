"""Run Baku Social from PyCharm or python run_api.py."""
from http.client import HTTPConnection, HTTPException
import json
import socket

import uvicorn

HOST = "127.0.0.1"
PORT = 8001


def already_running():
    with socket.socket() as sock:
        try:
            sock.bind((HOST, PORT))
        except OSError as error:
            import errno
            if error.errno != errno.EADDRINUSE:
                raise
        else:
            return False
    conn = HTTPConnection(HOST, PORT, timeout=3)
    try:
        conn.request("GET", "/")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(4096)).get("message") == "Baku Social API is running"
    except (OSError, HTTPException, ValueError, AttributeError):
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    if already_running():
        print(f"Baku Social is already running. Open http://{HOST}:{PORT}/site/")
    else:
        uvicorn.run("api:app", host=HOST, port=PORT, reload=True)
