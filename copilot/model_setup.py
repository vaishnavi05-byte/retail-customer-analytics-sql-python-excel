"""Opt-in, revision-pinned MiniLM download. No remote code or runtime downloads."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
BASE = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/"
FILES = {
    "tokenizer.json": (466247, "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    "onnx/model_quint8_avx2.onnx": (23046789, "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
}
CACHE = Path(os.environ.get("RETAIL_MODEL_DIR", Path.home() / ".cache" / "retail-analyst" / REVISION))


def paths():
    return [CACHE / Path(f).name for f in FILES]


def verified(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def install():
    CACHE.mkdir(parents=True, exist_ok=True)
    for (name, (size, digest)), target in zip(FILES.items(), paths()):
        if verified(target, size, digest):
            continue
        print(f"Downloading {name} from sentence-transformers/all-MiniLM-L6-v2", flush=True)
        with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as file:
            tmp = Path(file.name)
        try:
            with urlopen(BASE + name, timeout=60) as src, tmp.open("wb") as dest:
                while chunk := src.read(262144):
                    dest.write(chunk)
                    if dest.tell() > size:
                        raise ValueError("Unexpected model file length.")
            if not verified(tmp, size, digest):
                raise ValueError("Model checksum mismatch.")
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    print("MiniLM verified in", CACHE)


if __name__ == "__main__":
    install()
