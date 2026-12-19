"""Which model files vj needs, where it gets them, and the sha256 check.

The model isn't hosted yet. Until it is, point vj at a folder or URL that holds
the files below with --model-source, VJ_MODEL_SOURCE, or `source` in the
config file (see README, "Use it").
"""
import hashlib
import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "v0.3"
BASE_MODEL = "Qwen/Qwen3.5-2B"

# Where the files will live once the Hugging Face repo exists.
# "{version}" is replaced by the model version, e.g. v0.2.
DEFAULT_SOURCE = "https://huggingface.co/codecustard/vision-judge/resolve/{version}"

# name -> (size in bytes, sha256). "gguf" files are for llama.cpp (CPU and
# Apple Silicon); "lora" files are the adapter for transformers on CUDA.
MANIFEST = {
    "v0.3": {
        "gguf": {
            "vj-v0.3-Q4_K_M.gguf": (1285213152, "76153e2b29667ace1ab4fe2771829396c195c8de4cc568f42743f50acd096430"),
            "mmproj-vj-v0.3-F16.gguf": (668226592, "daf7e97c7c2c89993876790724148b3109a1aa56d340ad6e2c54906f43dffa0e"),
        },
        "lora": {
            "lora/adapter_config.json": (1224, "cfb12121607636a79eaa0efb50c1fbb7c463ce8d36342fbb81597142cd2d74ee"),
            "lora/adapter_model.safetensors": (67332688, "c04a79457c2cd36349e6397e2461f7012703b6d5baca398d395189a144cebee0"),
        },
    },
    "v0.2": {
        "gguf": {
            "vj-v0.2-Q4_K_M.gguf": (1285213152, "bc32ba5a62cc775a9e2a5b9933df8969571c3b20eef8b804f3a1e5dc0c1212a9"),
            "mmproj-vj-v0.2-F16.gguf": (668226592, "77d7cb2a85629bfeee146d43be07cc54394926e9aeb0822cd7a820b360817289"),
        },
        "lora": {
            "lora/adapter_config.json": (1224, "cfb12121607636a79eaa0efb50c1fbb7c463ce8d36342fbb81597142cd2d74ee"),
            "lora/adapter_model.safetensors": (67332688, "809ccfc4130f934e2eca837d2c51ecd1fba5a853bda6717b3712b760eb581143"),
        },
    },
}


class ModelError(RuntimeError):
    pass


def config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "vj" / "config.toml"


def cache_dir():
    if os.environ.get("VJ_CACHE"):
        return Path(os.environ["VJ_CACHE"])
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "vj"


def read_config():
    p = config_path()
    if not p.exists():
        return {}
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        import tomli as tomllib
    return tomllib.loads(p.read_text())


def resolve_source(cli_value=None):
    """--model-source, then VJ_MODEL_SOURCE, then the config file, then the default."""
    return cli_value or os.environ.get("VJ_MODEL_SOURCE") or read_config().get("source") or DEFAULT_SOURCE


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def _fetch(src, dest, log):
    """Copy a local file or download a URL to dest (atomically)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=dest.name + ".")
    os.close(fd)
    try:
        if src.startswith(("http://", "https://")):
            log(f"downloading {src}")
            with urllib.request.urlopen(src, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
        else:
            p = Path(src.removeprefix("file://")).expanduser()
            if not p.exists():
                raise ModelError(f"model file not found: {p}")
            log(f"copying {p}")
            shutil.copyfile(p, tmp)
        os.replace(tmp, dest)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def ensure(version, kind, source, log=lambda m: print(m, file=sys.stderr)):
    """Make sure the model files are in the cache and match their sha256.

    Returns {name: path}. Files already cached and verified are not fetched
    again (a .ok marker records the check).
    """
    if version not in MANIFEST:
        raise ModelError(f"unknown model {version!r}; known: {', '.join(MANIFEST)}")
    files = MANIFEST[version][kind]
    root = cache_dir() / version
    src_root = source.replace("{version}", version).rstrip("/")
    out = {}
    for name, (size, digest) in files.items():
        dest = root / name
        ok = dest.with_name(dest.name + ".ok")
        if not (dest.exists() and ok.exists() and ok.read_text().strip() == digest and dest.stat().st_size == size):
            _fetch(f"{src_root}/{name}", dest, log)
            got = sha256(dest)
            if got != digest:
                dest.unlink(missing_ok=True)
                raise ModelError(f"{name}: sha256 mismatch (got {got}, want {digest}); file removed")
            ok.write_text(digest)
        out[name] = dest
    return out
