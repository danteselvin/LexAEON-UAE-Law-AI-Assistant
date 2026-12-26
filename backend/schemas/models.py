from pydantic import BaseModel, Field


class Passage(BaseModel):
    document_id: str
    source: str
    page: int
    content: str
    article: int | None = None
    title: str = ""
    url: str | None = None
    quote: str | None = None
    # Each group requires at least one matching term unless browsing by article.
    topics: list[list[str]] = Field(default_factory=list, exclude=True)
