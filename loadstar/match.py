"""语义意图检索：纯本地 TF-IDF + 余弦相似度，无外部依赖、无付费服务。

中文用字符 bigram（容忍未登录词），英文用词；两者混合。
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable

from .models import AgentRecord

_WORD = re.compile(r"[a-zA-Z0-9_]+")
_CJK = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    tokens: list[str] = _WORD.findall(text)
    # 中文：按连续汉字串取 bigram，单字串退化为单字
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
    return tokens


def _tfidf_vectors(docs: Iterable[list[str]]):
    docs = list(docs)
    n = len(docs)
    df: Counter[str] = Counter()
    for d in docs:
        df.update(set(d))
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
    vectors = []
    for d in docs:
        tf = Counter(d)
        vec = {t: (1 + math.log(c)) * idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append({t: v / norm for t, v in vec.items()})
    return vectors, idf


def search(records: list[AgentRecord], query: str, top_k: int = 10,
           min_score: float = 0.0) -> list[tuple[AgentRecord, float]]:
    if not records:
        return []
    doc_tokens = [tokenize(r.search_text()) for r in records]
    q_tokens = tokenize(query)
    if not q_tokens:
        return []
    vectors, idf = _tfidf_vectors(doc_tokens)
    q_tf = Counter(q_tokens)
    q_vec = {t: (1 + math.log(c)) * idf.get(t, 1.0) for t, c in q_tf.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    q_vec = {t: v / q_norm for t, v in q_vec.items()}

    scored: list[tuple[AgentRecord, float]] = []
    for rec, vec in zip(records, vectors):
        score = sum(v * q_vec.get(t, 0.0) for t, v in vec.items())
        if score >= min_score:
            scored.append((rec, round(score, 4)))
    scored.sort(key=lambda x: (-x[1], x[0].name))
    return scored[:top_k]
