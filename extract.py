import time
import ollama
from pydantic import BaseModel

MODEL = "qwen2.5"

# Change this whenever you change the prompt.
# pipeline.py will then re-check old headlines with the new prompt.
PROMPT_VERSION = "v3"


class PublicationCheck(BaseModel):
    launched_item: str
    is_new_publication: bool
    publication_name: str | None
    publisher: str | None
    topic: str | None


PROMPT = """You review news headlines for a media-monitoring company that tracks NEWS SOURCES.
Decide if the headline announces the launch of a NEW news publication.

A new publication is a NEW, PUBLIC outlet that publishes news, journalism or editorial
content for readers: a news website, an online or print magazine, a news newsletter,
or a newsroom.

These are NOT new publications:
- books, art books, reports, research papers, fact sheets (the word "publication"
  alone usually means one of these)
- a new issue, edition, format, design or redesign of an EXISTING publication
- newsletters of companies, government agencies, schools, alumni groups or politicians
  that mainly promote their own organization (internal or corporate communications)
- apps, software, tools or platforms, even if they are for newsletters or news
- products, AI models, events, stores, or staff changes

These DO count as new publications:
- a magazine or newsletter with editorial content for the public, even if a company
  publishes it (for example, a hotel group's new travel magazine, or a game company's
  new magazine about games)
- a new, separately named newsletter or magazine launched by an existing news outlet
  (but not a new issue or a redesign of something that already exists)

Field rules:
- launched_item: what is being launched, in 1 to 3 words
  (for example: magazine, news website, newsletter, newsroom, new issue, redesign,
  corporate newsletter, book, report, app, tool, AI model).
- If is_new_publication is false, set publication_name, publisher and topic to null.
- publication_name: the name of the new publication ONLY if the headline states it, otherwise null.
  Do not use the publisher's name as the publication name.
- publisher: the organization launching it. The "Source" is only the site that reported the news, NOT the publisher.
- topic: 1 to 4 words describing what the publication covers, otherwise null.
- Ignore labels like "Exclusive" or "Breaking".
- Never guess. Use null when the headline does not say it.

Headline: {title}
Source: {source}"""


def clean(value):
    """Small models sometimes write the text "null" instead of a real null. Fix it in code."""
    if value is None:
        return None
    value = value.strip()
    if value.lower() in ("", "null", "none", "n/a", "unknown"):
        return None
    return value


def check(title, source):
    """Ask the model to classify one headline and return structured data."""
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT.format(title=title, source=source)}],
        format=PublicationCheck.model_json_schema(),
        options={"temperature": 0},
    )
    result = PublicationCheck.model_validate_json(response.message.content)

    result.publication_name = clean(result.publication_name)
    result.publisher = clean(result.publisher)
    result.topic = clean(result.topic)
    if not result.is_new_publication:
        result.publication_name = result.publisher = result.topic = None
    return result


if __name__ == "__main__":
    # (title, source, expected answer)
    tests = [
        ("Exclusive / Searchlight Institute launches new magazine", "Semafor", True),
        ("Daily Home Magazine Launches New Online Publication Covering Home, Lifestyle, Health and Everyday Living", "The National Law Review", True),
        ("PRAEVIS NEWS Launches Independent Transportation and Logistics Publication", "Kitsap Sun", True),
        ("UNESCO launches new publication related to Human Rights", "UNESCO", False),
        ("Rankin Launches New Photography Book CONTACT", "The Impression", False),
        ("Kelley Blue Book Launches New Tool to Help Drivers Decide Whether to Repair or Replace Their Vehicle", "Yahoo Finance", False),
        ("OpenAI launches new flagship model GPT-6.3 Astra", "Fortune", False),
    ]

    correct = 0
    start = time.perf_counter()

    for title, source, expected in tests:
        result = check(title, source)
        ok = result.is_new_publication == expected
        correct += ok
        print(f"{'✅' if ok else '❌'} {title[:60]}")
        print(f"   launched: {result.launched_item}  ->  new={result.is_new_publication}")
        print(f"   name={result.publication_name}, publisher={result.publisher}, topic={result.topic}\n")

    elapsed = time.perf_counter() - start
    print(f"Score: {correct}/{len(tests)}  |  Time: {elapsed:.1f}s  |  {elapsed/len(tests):.1f}s per headline")