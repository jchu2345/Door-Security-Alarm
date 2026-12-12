#!/usr/bin/env python3
"""Serve the build guide on your local Wi-Fi so an iPhone / iPad can open it. Nothing leaves your network.
Stop with Ctrl-C (or close the Terminal window)."""
import http.server, os, socket, subprocess, sys
sys.stdout.reconfigure(line_buffering=True)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
os.chdir(os.path.dirname(os.path.abspath(__file__)))
def run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception: return ""
ips = [ip for ip in (run(["ipconfig", "getifaddr", f"en{i}"]) for i in range(4)) if ip]
host = run(["scutil", "--get", "LocalHostName"])
page = "Door_Alarm_ELVIS_3D.html"
print("\n  Door Alarm build guide is now on your Wi-Fi.\n  On the iPhone / iPad (same Wi-Fi), open Safari and type ONE of these:\n")
if host: print(f"    http://{host}.local:{PORT}/{page}")
for ip in ips: print(f"    http://{ip}:{PORT}/{page}")
print("\n  Circuit animation (how it works):")
for ip in ips: print(f"    http://{ip}:{PORT}/circuit_lab/")
print("\n  Then Share → Add to Home Screen to get an app icon.")
print("  If macOS asks to allow incoming connections for Python, click Allow.")
print("  Keep this window open while you use it. Ctrl-C stops the server.\n")
class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".html": "text/html; charset=utf-8"}
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache"); super().end_headers()
    def log_message(self, fmt, *a): pass
class Srv(http.server.ThreadingHTTPServer):
    request_queue_size = 64          # browsers open many connections at once; the default 5 drops some
    daemon_threads = True
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)): return   # tab closed mid-download
        super().handle_error(request, client_address)
with Srv(("0.0.0.0", PORT), H) as srv:
    try: srv.serve_forever()
    except KeyboardInterrupt: print("  stopped.")
