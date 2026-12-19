"""Run the model: transformers on CUDA, llama.cpp (llama-server) elsewhere."""
import base64
import io
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from . import model as M
from .prompt import prepare_image, user_text

DEVICES = ("auto", "cuda", "metal", "cpu")
MAX_NEW_TOKENS = 24


def is_apple_silicon():
    return sys.platform == "darwin" and platform.machine() == "arm64"


def has_cuda():
    try:
        import torch
    except ImportError:
        return False
    return torch.cuda.is_available()


def pick_device(requested="auto"):
    if requested != "auto":
        return requested
    if has_cuda():
        return "cuda"
    if is_apple_silicon():
        return "metal"
    return "cpu"


class TransformersBackend:
    """CUDA: base model + LoRA adapter in bf16 (fp16 on GPUs without bf16)."""

    name = "transformers"

    def __init__(self, version, source, log):
        try:
            import torch
            from peft import PeftModel
            from transformers import AutoModelForMultimodalLM, AutoProcessor
        except ImportError as e:
            raise M.ModelError(f"CUDA needs the gpu extra: pip install 'vj[gpu]' ({e})") from None
        files = M.ensure(version, "lora", source, log)
        adapter = files["lora/adapter_model.safetensors"].parent
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        self.precision = str(dtype).removeprefix("torch.")
        log(f"loading {M.BASE_MODEL} + LoRA {version} on CUDA ({self.precision})")
        self.torch = torch
        self.proc = AutoProcessor.from_pretrained(M.BASE_MODEL)
        base = AutoModelForMultimodalLM.from_pretrained(M.BASE_MODEL, dtype=dtype, device_map="cuda")
        self.model = PeftModel.from_pretrained(base, str(adapter)).eval()

    def ask(self, image_path, note):
        msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": user_text(note)}]}]
        p = self.proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        enc = self.proc(text=[p], images=[prepare_image(image_path)], return_tensors="pt").to("cuda")
        with self.torch.no_grad():
            g = self.model.generate(**enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        return self.proc.batch_decode(g[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)[0]

    def close(self):
        pass


def find_llama_server():
    exe = os.environ.get("VJ_LLAMA_SERVER") or M.read_config().get("llama_server") or shutil.which("llama-server")
    if not exe:
        raise M.ModelError(
            "llama-server not found. Install llama.cpp (macOS: brew install llama.cpp; "
            "Linux: build it or use a release from github.com/ggml-org/llama.cpp) "
            "or set VJ_LLAMA_SERVER to its path."
        )
    return exe


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LlamaCppBackend:
    """CPU or Apple Silicon (Metal): Q4_K_M GGUF through llama-server.

    -np 1 -cram 0: one slot and no prompt cache, or the server can run out of
    memory on small machines.
    """

    name = "llama.cpp"
    precision = "Q4_K_M"

    def __init__(self, version, source, log, gpu=False, threads=None):
        files = M.ensure(version, "gguf", source, log)
        gguf = next(p for n, p in files.items() if not n.startswith("mmproj"))
        mmproj = next(p for n, p in files.items() if n.startswith("mmproj"))
        self.port = _free_port()
        cmd = [find_llama_server(), "-m", str(gguf), "--mmproj", str(mmproj),
               "--host", "127.0.0.1", "--port", str(self.port),
               "-np", "1", "-cram", "0", "-c", "4096", "-ngl", "99" if gpu else "0"]
        if threads:
            cmd += ["-t", str(threads)]
        log(f"starting llama-server ({'Metal' if gpu else 'CPU'}, {gguf.name})")
        self.logf = open(M.cache_dir() / "llama-server.log", "w")
        self.p = subprocess.Popen(cmd, stdout=self.logf, stderr=subprocess.STDOUT)
        self._wait_ready()

    def _url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def _wait_ready(self, timeout=600):
        t = time.time()
        while time.time() - t < timeout:
            if self.p.poll() is not None:
                raise M.ModelError(f"llama-server exited (code {self.p.returncode}); see {self.logf.name}")
            try:
                with urllib.request.urlopen(self._url("/health"), timeout=5) as r:
                    if r.status == 200:
                        return
            except (urllib.error.URLError, ConnectionError, OSError):
                pass
            time.sleep(1)
        self.close()
        raise M.ModelError(f"llama-server not ready after {timeout}s; see {self.logf.name}")

    def ask(self, image_path, note):
        buf = io.BytesIO()
        prepare_image(image_path).save(buf, "JPEG", quality=88)
        b64 = base64.b64encode(buf.getvalue()).decode()
        body = {
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
                {"type": "text", "text": user_text(note)}]}],
            "temperature": 0, "top_k": 1, "max_tokens": MAX_NEW_TOKENS, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(self._url("/v1/chat/completions"), json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.loads(r.read())
        return res["choices"][0]["message"]["content"] or ""

    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(10)
            except subprocess.TimeoutExpired:
                self.p.kill()
        self.logf.close()


def load(device, version, source, log, threads=None):
    if device == "cuda":
        return TransformersBackend(version, source, log)
    if device in ("metal", "cpu"):
        M.cache_dir().mkdir(parents=True, exist_ok=True)
        return LlamaCppBackend(version, source, log, gpu=device == "metal", threads=threads)
    raise M.ModelError(f"unknown device {device!r}; use one of {', '.join(DEVICES)}")
