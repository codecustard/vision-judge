"""Stand-in for llama-server in tests: /health and /v1/chat/completions only.

It answers from the note text, so tests can check the request was built right:
visitors "ok" when the note lists a visitor, "missing" when it lists none;
place "wrong" when the note says light=dark.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

args = sys.argv[1:]
port = int(args[args.index("--port") + 1])
assert "-np" in args and "-cram" in args and "--mmproj" in args, args


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send({"status": "ok"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        content = body["messages"][0]["content"]
        assert content[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        assert body["chat_template_kwargs"] == {"enable_thinking": False}
        text = content[1]["text"]
        note = text.split("Note:\n", 1)[1]
        v = "missing" if note.rstrip().endswith("visitors:") else "ok"
        p = "wrong" if "light=dark" in note else "ok"
        self._send({"choices": [{"message": {"content": json.dumps({"visitors": v, "place": p})}}]})


HTTPServer(("127.0.0.1", port), H).serve_forever()
