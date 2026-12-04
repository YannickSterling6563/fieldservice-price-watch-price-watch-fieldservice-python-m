from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from openai import OpenAI


API_BASE = "https://api.infrai.cc"
OPENAI_BASE_URL = "https://api.infrai.cc/v1"
COLLECTION = "fieldservice-price-catalog"


class InfraiError(RuntimeError):
    """A business response from the Infrai envelope."""


@dataclass
class WorkOrder:
    work_order_id: str
    catalog_sku: str
    catalog_amount: float
    photo_urls: list[str] = field(default_factory=list)
    dispatch_status: str = "queued"
    technician_follow_up: str = ""


@dataclass(frozen=True)
class PriceDecision:
    status: str
    competitor_amount: float
    technician_follow_up: str


class InfraiHTTP:
    def __init__(self, key: str | None = None) -> None:
        self.key = key or os.environ["INFRAI_API_KEY"]

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(3):
            request = Request(
                API_BASE + path,
                data=payload,
                method="POST",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            )
            try:
                with urlopen(request, timeout=20) as response:
                    raw = json.loads(response.read().decode("utf-8"))
                    status = response.status
            except HTTPError as error:
                raw = json.loads(error.read().decode("utf-8"))
                status = error.code
            except URLError as error:
                if attempt == 2:
                    raise InfraiError(str(error)) from error
                time.sleep(2**attempt)
                continue
            if not raw.get("ok"):
                detail = raw.get("error", {})
                raise InfraiError(f"{detail.get('code', 'request_rejected')}: {detail}")
            if status == 429:
                time.sleep(2**attempt)
                continue
            return raw["data"]
        raise InfraiError("request retry budget exhausted")

    def delete(self, path: str) -> dict[str, Any]:
        request = Request(
            API_BASE + path,
            method="DELETE",
            headers={"Authorization": f"Bearer {self.key}"},
        )
        try:
            with urlopen(request, timeout=20) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raw = json.loads(error.read().decode("utf-8"))
        if not raw.get("ok"):
            detail = raw.get("error", {})
            raise InfraiError(f"{detail.get('code', 'request_rejected')}: {detail}")
        return raw.get("data", {})


class PriceWatchService:
    def __init__(self, client: InfraiHTTP, ai: OpenAI | None = None) -> None:
        self.client = client
        self.ai = ai or OpenAI(api_key=client.key, base_url="https://api.infrai.cc/v1")

    def scrape_listing(self, url: str) -> str:
        result = self.client.post("/v1/web/scrape", {"url": url, "format": "text"})
        return str(result.get("content", result))

    def prepare_catalog(self, item: dict[str, str]) -> None:
        embedding = self._embedding(item["description"])
        self.client.post("/v1/vector/collection/create", {
            "collection": COLLECTION,
            "dimension": len(embedding),
            "metric": "cosine",
            "metadata": {"domain": "field-service", "sku": item["sku"]},
        })
        self.client.post("/v1/vector/upsert", {
            "collection": COLLECTION,
            "vectors": [{"id": item["sku"], "embedding": embedding, "metadata": item}],
        })

    def inspect_observation(self, order: WorkOrder, observation: str) -> PriceDecision:
        query_embedding = self._embedding(observation)
        matches = self.client.post("/v1/vector/query", {
            "collection": COLLECTION,
            "embedding": query_embedding,
            "top_k": 5,
            "filter": {"sku": order.catalog_sku},
            "include_metadata": True,
        })
        candidates = [json.dumps(match) for match in matches.get("matches", [])]
        ranked = self.client.post("/v1/ai/rerank", {
            "query": observation,
            "candidates": candidates,
            "top_k": 1,
            "model": "auto",
            "vendor": "cohere",
        })
        amount = self._amount(observation, ranked)
        decision = decide_price(order.catalog_amount, amount)
        order.dispatch_status = "technician_review" if decision.status == "review_required" else "monitored"
        order.technician_follow_up = decision.technician_follow_up
        return decision

    def schedule_check(self, task_url: str) -> str:
        result = self.client.post("/v1/cron/create", {"cron_expr": "0 8 * * *", "task": task_url})
        return str(result["job_id"])

    def cancel_check(self, job_id: str) -> None:
        self.client.delete(f"/v1/cron/delete/{job_id}")

    def _embedding(self, text: str) -> list[float]:
        result = self.ai.embeddings.create(model="auto", input=text)
        return list(result.data[0].embedding)

    @staticmethod
    def _amount(observation: str, ranked: dict[str, Any]) -> float:
        values = [token.rstrip(".,") for token in observation.split() if token.replace(".", "", 1).isdigit()]
        if values:
            return float(values[-1])
        return float(ranked.get("items", [{}])[0].get("metadata", {}).get("amount", 0))


def decide_price(catalog_amount: float, competitor_amount: float) -> PriceDecision:
    threshold = catalog_amount * 0.95
    status = "review_required" if competitor_amount <= threshold else "monitor"
    follow_up = "Confirm the competitor scope before dispatch." if status == "review_required" else "No technician action until the next check."
    return PriceDecision(status, competitor_amount, follow_up)
