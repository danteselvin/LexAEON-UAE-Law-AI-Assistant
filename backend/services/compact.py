"""CPU-only MiniLM retrieval and FLAN-T5 generation using quantized ONNX weights."""
from functools import lru_cache
from threading import RLock

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from backend.download_models import MODEL_DIR

# Limit concurrent inference and memory spikes on single-worker demo hosts.
_lock = RLock()


@lru_cache(maxsize=3)
def session(name):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    return ort.InferenceSession(str(MODEL_DIR / f"{name}.onnx"), options,
                                providers=["CPUExecutionProvider"])


@lru_cache(maxsize=2)
def tokenizer(name):
    tok = Tokenizer.from_file(str(MODEL_DIR / f"{name}.json"))
    tok.enable_truncation(max_length=192 if name == "mini" else 384)
    return tok


def embed(texts):
    with _lock:
        model = session("mini")
        vectors = []
        for text in texts:
            tokens = tokenizer("mini").encode(text)
            inputs = {
                "input_ids": np.array([tokens.ids], dtype=np.int64),
                "attention_mask": np.array([tokens.attention_mask], dtype=np.int64),
                "token_type_ids": np.array([tokens.type_ids], dtype=np.int64),
            }
            hidden = model.run(["last_hidden_state"], inputs)[0]
            vector = hidden[0, inputs["attention_mask"][0].astype(bool)].mean(axis=0)
            vectors.append(vector / max(np.linalg.norm(vector), 1e-9))
        return np.asarray(vectors, dtype=np.float32)


def generate(question, passage):
    """Decode a short span. The caller must validate this against the source."""
    with _lock:
        tok = tokenizer("flan")
        tokens = tok.encode(f"question: {question} context: {passage}")
        mask = np.array([tokens.attention_mask], dtype=np.int64)
        hidden = session("encoder").run(["last_hidden_state"], {
            "input_ids": np.array([tokens.ids], dtype=np.int64), "attention_mask": mask
        })[0]
        decoder = session("decoder")
        ids = [0]  # T5 starts decoding from the pad token.
        for _ in range(24):
            logits = decoder.run(["logits"], {
                "input_ids": np.array([ids], dtype=np.int64),
                "encoder_hidden_states": hidden,
                "encoder_attention_mask": mask,
            })[0]
            token = int(logits[0, -1].argmax())
            if token == 1:  # end of sequence
                break
            ids.append(token)
            if tok.decode([token]).strip() in {".", "!", "?"}:
                break
        return tok.decode(ids[1:], skip_special_tokens=True).strip()
