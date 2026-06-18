"""Vietnamese-first phrase mining for supervised learning.

Extracts unigrams + bigrams from clip text, dropping common function words so the
promoted phrases are meaningful drama cues rather than glue words. The character
class ``À-ỹ`` covers Vietnamese diacritics.
"""

from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"[0-9a-zà-ỹ]+")
_MIN_TOKEN_LEN = 2

# Common Vietnamese function words; pronouns like bà/cô/con stay (drama-relevant).
STOPWORDS = {
    "và", "là", "của", "có", "không", "một", "những", "cho", "được", "này",
    "đó", "ở", "ra", "khi", "thì", "mà", "cũng", "đã", "sẽ", "rồi", "nên",
    "vì", "với", "các", "để", "đi", "lại", "ai", "gì", "nào", "thế", "rất",
    "quá", "thôi", "nhé", "à", "ừ", "vậy", "đây", "kia", "ấy", "trong", "ngoài",
}


def mine_phrases(text: str) -> set[str]:
    tokens = [t for t in _TOKEN_RE.findall(text.lower()) if len(t) >= _MIN_TOKEN_LEN]
    phrases: set[str] = set()
    for token in tokens:
        if token not in STOPWORDS:
            phrases.add(token)
    for first, second in zip(tokens, tokens[1:]):
        if first in STOPWORDS and second in STOPWORDS:
            continue
        phrases.add(f"{first} {second}")
    return phrases
