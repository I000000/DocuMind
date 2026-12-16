"""Prompt-шаблоны для RAG и суммаризации.

Гибридный подход для 1.5b:
- Инструкции на английском (модель лучше им следует)
- Few-shot примеры на русском (задают язык ответа)
- NO_ANSWER — одна строка без агрессии (иначе 1.5b отказывается
  даже на вопросы с очевидным ответом)
- Для Summarize: английские инструкции + явное "Write in Russian"
  + запрет markdown
"""

from documind_ml.retrieval import SearchHit

# Маркер, который модель должна вернуть, если ответа нет в контексте.
# Должен совпадать с NO_ANSWER_TOKEN в server.py.
NO_ANSWER_TOKEN = "NO_ANSWER"


def build_rag_prompt(question: str, hits: list[SearchHit]) -> str:
    """Собирает RAG-промпт с пронумерованными цитатами.

    Инструкции на английском — 1.5b лучше им следует. Пример ответа
    на русском — задаёт язык. NO_ANSWER — одна строка, без «РОВНО
    одно слово, никаких других слов» (это вызывало паранойю и отказ
    на валидных вопросах).
    """
    excerpts = []
    for i, hit in enumerate(hits, 1):
        page = f" (стр. {hit.page})" if hit.page else ""
        excerpts.append(f"[{i}]{page}\n{hit.content}")

    context = "\n\n---\n\n".join(excerpts)

    return f"""You are a document assistant. Answer the user's question using ONLY the document excerpts below.
Do NOT use outside knowledge.

DOCUMENT EXCERPTS:
---
{context}
---

QUESTION: {question}

INSTRUCTIONS:
- Answer in the SAME language as the question (Russian question → Russian answer).
- Extract CONCRETE FACTS from the excerpts: technologies, companies, projects, achievements, dates, numbers.
- Be helpful: list what IS in the excerpts, even if the information is partial. Do NOT refuse just because the excerpts are incomplete.
- Do NOT just say "the excerpts mention X" — list the actual details.
- End with "Sources: [1], [2]" (or "Источники: [1], [2]" for Russian) listing the excerpts you used.
- Only if the excerpts are completely unrelated to the question, respond with exactly: {NO_ANSWER_TOKEN}

EXAMPLE OF A BAD ANSWER: "[1] and [2] indicate work experience with Go."
EXAMPLE OF A GOOD ANSWER: "Кандидат работает с Go, включая concurrency (горутины, каналы, mutex), gRPC, REST API, WebSocket, Gin, JWT. В проекте Inventory Management System реализован outbox pattern с Kafka, circuit breaker и graceful shutdown. Источники: [1], [2]"

ANSWER:"""


def build_summary_prompt(document_title: str, chunks: list[str], max_points: int) -> str:
    """Собирает промпт для суммаризации документа.

    Инструкции на английском (следование), явное "Write in Russian"
    (язык), запрет markdown (парсер не снимает ### и т.п.).
    Маркеры Summary: / Key points: — на английском, их парсит
    _parse_summary в server.py.
    """
    content = "\n\n".join(chunks)

    return f"""Summarize the document titled "{document_title}".
Highlight the {max_points} most important points.

DOCUMENT CONTENT:
---
{content}
---

RULES:
- Write the summary AND key points in RUSSIAN (на русском языке). The document is in Russian.
- Do NOT use markdown: no **, no *, no #, no backticks.
- Format the output exactly as:

Summary: <one paragraph in Russian>

Key points:
- <point 1 in Russian>
- <point 2 in Russian>

- Summary: max 200 words.
- Provide exactly {max_points} key points.
- Each key point is a complete sentence, not a heading (no "Опыт работы:" / "Education:").
- Keep the markers "Summary:" and "Key points:" in English, as shown.

OUTPUT:"""