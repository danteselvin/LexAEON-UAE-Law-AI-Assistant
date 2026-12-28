"""Vercel entrypoint for the read-only, CPU-only public demo."""
import os
from pathlib import Path
from backend import download_models

# Bundle the verified weights at build time, outside the local ignored cache.
download_models.MODEL_DIR = Path(__file__).resolve().parent / "weights"
if __name__ == "__main__":
    download_models.download()
else:
    os.environ.update(LEX_UPLOADS="false", LEX_RETRIEVAL="compact",
                      LEX_OLLAMA="false", OMP_NUM_THREADS="1",
                      OPENBLAS_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false")
    import onnxruntime as ort
    ort.disable_telemetry_events()
    from backend.app import app

