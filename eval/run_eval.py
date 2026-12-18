"""Lightweight evaluation runner for the Agentic RAG workflow."""

import json
import time
from pydantic import BaseModel, Field

from app.rag.workflow import ask, llm


class JudgeScore(BaseModel):
    groundedness: int = Field(ge=1, le=5, description="1-5: answer is grounded without hallucination")
    relevance: int = Field(ge=1, le=5, description="1-5: answer directly addresses the question")
    reason: str = Field(description="Brief one-sentence justification")


GOLDEN_DATASET = [
    {
        "question": "Hello, how are you?",
        "expected_source": "direct",
    },
    {
        "question": "How do I connect to the company VPN?",
        "expected_source": "private_kb",
    },
    {
        "question": "What is our password reset policy?",
        "expected_source": "private_kb",
    },
    {
        "question": "What is the latest Microsoft Teams outage guidance?",
        "expected_source": "web_search",
    },
]


def judge_answer(question: str, answer: str, source_used: str) -> JudgeScore:
    judge = llm().with_structured_output(JudgeScore, method="json_mode")
    return judge.invoke(
        f"""Evaluate the assistant's answer.
Question: {question}
Source used: {source_used}
Answer: {answer}

Score groundedness (1-5) and relevance (1-5).
Return valid JSON with keys: groundedness, relevance, reason."""
    )


def main():
    results = []
    for item in GOLDEN_DATASET:
        q = item["question"]
        expected = item["expected_source"]
        t0 = time.perf_counter()
        res = ask(q)
        latency = round(time.perf_counter() - t0, 2)

        source_used = res.get("source_used", "")
        answer = res.get("answer", "")
        retries = res.get("retry_count", 0)
        score = judge_answer(q, answer, source_used)

        results.append({
            "question": q,
            "expected_source": expected,
            "actual_source": source_used,
            "source_match": source_used == expected,
            "groundedness": score.groundedness,
            "relevance": score.relevance,
            "retries": retries,
            "latency_s": latency,
            "reason": score.reason,
        })

    total = len(results)
    source_acc = sum(r["source_match"] for r in results) / total * 100
    avg_ground = sum(r["groundedness"] for r in results) / total
    avg_rel = sum(r["relevance"] for r in results) / total
    avg_lat = sum(r["latency_s"] for r in results) / total

    print(json.dumps(results, indent=2))
    print("\n--- Evaluation Summary ---")
    print(f"Samples:          {total}")
    print(f"Source Accuracy:  {source_acc:.1f}%")
    print(f"Avg Groundedness: {avg_ground:.2f} / 5")
    print(f"Avg Relevance:    {avg_rel:.2f} / 5")
    print(f"Avg Latency:      {avg_lat:.2f}s")


if __name__ == "__main__":
    main()
