"""Check a running compact LexAEON instance with public questions only."""
import argparse

import httpx


def check(url, public):
    with httpx.Client(base_url=url.rstrip("/"), timeout=120, follow_redirects=True) as client:
        page = client.get("/app").raise_for_status()
        assert "LexAEON" in page.text
        health = client.get("/health").raise_for_status().json()
        assert health["model_loaded"] and health["retrieval"] == "compact", health
        assert health["generator"] == "flan-t5-small"
        if public:
            assert not health["uploads"]
            assert client.post("/api/documents/upload", content=b"test").status_code == 403

        def ask(text):
            return client.post("/api/chat/message", json={"message": text}).raise_for_status().json()

        result = ask("What is the maximum length of a workweek?")
        assert result["mode"] == "flan-t5" and "48 hours" in result["answer"]
        assert result["answer"] in result["context"]
        source = result["sources"][0]
        assert source["article"] == 17 and source["url"].endswith("#page=15")
        result = ask("What is the notice period for an apartment lease?")
        assert result["mode"] == "insufficient" and result["sources"] == []
        print("PASS | compact models, semantic retrieval, generation, citation and abstention")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8000")
    parser.add_argument("--public", action="store_true", help="Require uploads to be disabled")
    args = parser.parse_args()
    check(args.url, args.public)
