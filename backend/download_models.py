"""Fetch the pinned public ONNX files at build time, never at query time."""
import hashlib
from pathlib import Path
from shutil import copyfileobj
from urllib.request import Request, urlopen

MODEL_DIR = Path(__file__).resolve().parent / ".models"
MINILM = "Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9"
FLAN = "Xenova/flan-t5-small/resolve/311454e83bc784267fd7eef5940ee854144abbec"
FILES = {
    "mini.json": (MINILM, "tokenizer.json",
                  "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
    "flan.json": (FLAN, "tokenizer.json",
                  "d7af4599a1914d04aaf44839418757f40ccca4c78033edeba369484978378335"),
    "mini.onnx": (MINILM, "onnx/model_quantized.onnx",
                  "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
    "encoder.onnx": (FLAN, "onnx/encoder_model_quantized.onnx",
                     "968ce399b8dcdfd4c36833db51e9f78f327f7272ee9e2777fc2b3c8693208e90"),
    "decoder.onnx": (FLAN, "onnx/decoder_model_quantized.onnx",
                     "7f090cbd1281a9c896a070b424ceb18df45da6e78d16895a14c72387708db216"),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download():
    MODEL_DIR.mkdir(exist_ok=True)
    for name, (repo, path, expected) in FILES.items():
        target = MODEL_DIR / name
        if target.is_file() and digest(target) == expected:
            continue
        print(f"Fetching {name}", flush=True)
        temp = target.with_suffix(".part")
        request = Request(f"https://huggingface.co/{repo}/{path}")
        if temp.exists():
            request.add_header("Range", f"bytes={temp.stat().st_size}-")
        with urlopen(request, timeout=90) as source:
            with temp.open("ab" if source.status == 206 else "wb") as dest:
                copyfileobj(source, dest)
        if digest(temp) != expected:
            temp.unlink(missing_ok=True)
            raise ValueError(f"Integrity check failed for {name}")
        temp.replace(target)


if __name__ == "__main__":
    download()
