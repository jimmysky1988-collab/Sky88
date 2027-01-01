"""Layanan penghubung SKY AI: OpenAI membuat draf, Claude meninjau."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "10000"))
MAX_BODY = 100_000


def provider_post(url, headers, payload):
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urlopen(req, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Jangan pernah mengembalikan header atau kredensial ke pemanggil.
        detail = exc.read(2000).decode("utf-8", "replace")
        raise RuntimeError(f"Penyedia AI menolak permintaan (HTTP {exc.code}): {detail}") from None
    except URLError as exc:
        raise RuntimeError(f"Tidak dapat menghubungi penyedia AI: {exc.reason}") from None


def run_pipeline(task):
    openai_key = os.environ.get("OPENAI_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    openai_model = os.environ.get("OPENAI_MODEL")
    claude_model = os.environ.get("CLAUDE_MODEL")
    missing = [
        name for name, value in (
            ("OPENAI_API_KEY", openai_key),
            ("ANTHROPIC_API_KEY", anthropic_key),
            ("OPENAI_MODEL", openai_model),
            ("CLAUDE_MODEL", claude_model),
            ("SKY_AI_ACCESS_TOKEN", os.environ.get("SKY_AI_ACCESS_TOKEN")),
        ) if not value
    ]
    if missing:
        raise ValueError("Konfigurasi belum lengkap: " + ", ".join(missing))

    draft_result = provider_post(
        os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions",
        {"Authorization": "Bearer " + openai_key},
        {"model": openai_model, "messages": [{"role": "user", "content": task}]},
    )
    draft = draft_result["choices"][0]["message"]["content"]

    review_prompt = (
        "Tinjau draf untuk menjawab tugas. Perbaiki kekeliruan dan kejelasan. "
        "Jangan mengarang fakta; tandai ketidakpastian bila perlu. Berikan hasil akhir saja.\n\n"
        f"TUGAS:\n{task}\n\nDRAF GPT:\n{draft}"
    )
    review_result = provider_post(
        os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/") + "/v1/messages",
        {"x-api-key": anthropic_key, "anthropic-version": "2023-06-01"},
        {
            "model": claude_model,
            "max_tokens": 8000,
            "messages": [{"role": "user", "content": review_prompt}],
        },
    )
    final_text = "".join(
        block.get("text", "") for block in review_result.get("content", [])
        if block.get("type") == "text"
    )
    return {"draft": draft, "reviewed_result": final_text}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.respond(200, {"status": "ok", "service": "SKY AI"})
        return self.respond(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/run":
            return self.respond(404, {"error": "Not found"})
        expected = os.environ.get("SKY_AI_ACCESS_TOKEN")
        supplied = self.headers.get("Authorization", "")
        if not expected or supplied != "Bearer " + expected:
            return self.respond(401, {"error": "Unauthorized"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY:
                return self.respond(413, {"error": "Ukuran permintaan tidak valid"})
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            task = data.get("task", "").strip()
            if not task or len(task) > 20_000:
                return self.respond(400, {"error": "Isi 'task' wajib diisi (maksimal 20.000 karakter)"})
            return self.respond(200, run_pipeline(task))
        except (ValueError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
            return self.respond(400, {"error": str(exc)})
        except Exception:
            return self.respond(500, {"error": "Terjadi kesalahan internal"})


if __name__ == "__main__":
    print(f"SKY AI listening on {HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
