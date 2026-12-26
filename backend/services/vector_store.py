import re
from collections import OrderedDict
from threading import RLock
from time import monotonic

from backend.core.config import settings
from backend.schemas.models import Passage
from backend.services.document_processor import load_library

# Only discard question scaffolding. A missing qualifier (probation, rent,
# maternity, etc.) should veto a match even when cosine similarity is high.
STOP = set("""
a an and are as at be by can could do does did for from get given give have has how
i if in is it its law labour labor long many may me much must my of on or our per
please should tell that the their there this to uae under what when where which who
will with would you your about according say says explain describe document pdf
article section required require rules rule typically usual standard maximum minimum
limit allowed entitled entitlement duration apply applies need amount each typical
""".split())
ALIASES = {
    "costs": "cost", "periods": "period", "benefits": "benefit", "yearly": "year",
    "vacation": "annual", "salary": "pay", "wage": "pay",
    "paid": "pay", "payment": "pay", "calculate": "calculation", "calculated": "calculation",
    "employees": "worker", "employee": "worker", "workers": "worker",
    "terminated": "termination", "terminating": "termination", "terminate": "termination",
    "work": "working", "worked": "working", "length": "duration", "probationary": "probation",
    "daily": "day", "weekly": "week", "contracts": "contract",
    "hours": "hour", "days": "day", "years": "year", "months": "month", "weeks": "week",
    "one": "1", "two": "2", "six": "6", "thirty": "30", "ninety": "90",
}
LOCK = RLock()
_model = None
QUANTITY = re.compile(r"\b(how (long|many|much)|duration|length|minimum|maximum)\b", re.I)
NUMBER = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|thirty|ninety)\b", re.I)


def terms(text: str) -> set[str]:
    words = re.findall(r"[^\W_]+", text.casefold().replace("’s", "").replace("'s", ""))
    return {ALIASES.get(word, word) for word in words} - STOP


def encode(texts):
    global _model
    with LOCK:
        if settings.retrieval == "compact":
            from backend.services.compact import embed
            return embed(texts)
        if _model is None:
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(2)
            _model = SentenceTransformer(
                "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu"
            )
        return _model.encode(texts, normalize_embeddings=True, show_progress_bar=False).astype("float32")


def model_loaded():
    return library.index is not None and library.backend == settings.retrieval


class VectorStore:
    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.tokens = [terms(p.title + " " + p.content) for p in passages]
        self.index = None
        self.backend = None
        self.title_vectors = None

    def build(self):
        with LOCK:
            if settings.retrieval != "keyword" and self.backend != settings.retrieval:
                import faiss

                vectors = encode([p.title + " " + p.content for p in self.passages])
                index = faiss.IndexFlatIP(vectors.shape[1])
                index.add(vectors)
                if all(p.article for p in self.passages):
                    self.title_vectors = encode([p.title for p in self.passages])
                self.index = index
                self.backend = settings.retrieval

    def _semantic_match(self, keys, i, scores):
        # Relax one missing word only when both the passage and the title
        # independently support the paraphrase. Never relax a number.
        if self.title_vectors is None or len(scores) < 2:
            return False
        if scores[0] < 0.55 or scores[0] - scores[1] < 0.10:
            return False
        missing = keys - self.tokens[i]
        if len(missing) != 1:
            return False
        word = next(iter(missing))
        if not word.isalpha() or len(word) < 4:
            return False
        similarities = self.title_vectors @ encode([word])[0]
        return similarities.argmax() == i and similarities[i] >= 0.60

    def search(self, query: str, top_k: int = 3) -> list[Passage]:
        article = re.search(r"\barticle\s*\(?(\d+)\)?", query, re.I)
        keys = terms(query)
        if article:
            keys.discard(article[1])
        if not article and not keys - {"day", "month", "year", "week", "period", "leave",
                                       "working", "worker", "employer", "pay", "service", "contract"}:
            return []
        self.build()
        if settings.retrieval != "keyword" and self.index is not None:
            scores, ids = self.index.search(encode([query]), len(self.passages))
            candidates = zip(ids[0], scores[0])
        else:
            candidates = enumerate([0.0] * len(self.passages))

        ranked = []
        for position, (i, similarity) in enumerate(candidates):
            p = self.passages[i]
            if article and p.article != int(article[1]):
                continue
            tokens = self.tokens[i]
            if keys - tokens or (not article and any(keys.isdisjoint(group) for group in p.topics)):
                if (article or position != 0 or settings.retrieval != "compact"
                        or len(p.topics) != 1 or not self._semantic_match(keys, i, scores[0])):
                    continue
            # Do not answer a duration/quantity request from a mention alone.
            if QUANTITY.search(query) and not NUMBER.search(p.content):
                continue
            if p.article == 9 and "notice" in tokens and "worker" in keys and "employer" not in keys:
                continue
            if p.article:
                # A lower bound alone cannot establish a maximum or vice versa.
                if "maximum" in query.lower() and re.search(r"\b(at least|minimum)\b", p.content, re.I):
                    continue
                if "minimum" in query.lower() and re.search(r"\b(up to|hours limit)\b", p.content, re.I):
                    continue
            title_hits = len(keys & terms(p.title))
            rank = float(similarity) + 0.16 * title_hits + len(keys) / (1 + len(tokens))
            ranked.append((rank, p))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        return [p for _, p in ranked[:top_k]]


library = VectorStore(load_library())


class UploadCache:
    """Per-process, unlisted document handles. No global search over uploads."""
    def __init__(self):
        self.entries = OrderedDict()
        self.lock = RLock()

    def _expire(self):
        now = monotonic()
        while self.entries and next(iter(self.entries.values()))[0] <= now:
            self.entries.popitem(last=False)

    def put(self, doc_id, store):
        with self.lock:
            self._expire()
            self.entries[doc_id] = (monotonic() + 1800, store)
            if len(self.entries) > 8:
                self.entries.popitem(last=False)

    def get(self, doc_id):
        with self.lock:
            self._expire()
            return self.entries.get(doc_id, (None, None))[1]


uploads = UploadCache()
