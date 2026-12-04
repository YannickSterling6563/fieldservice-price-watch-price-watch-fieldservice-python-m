from src.price_watch import decide_price


def test_competitor_five_percent_below_catalog_requires_technician_review() -> None:
    decision = decide_price(100.0, 90.0)
    assert decision.status == "review_required"
    assert decision.technician_follow_up == "Confirm the competitor scope before dispatch."



def test_query_matches_are_passed_to_rerank() -> None:
    import json
    from src.price_watch import PriceWatchService, WorkOrder

    match = {"id": "filter", "metadata": {"amount": 90}}

    class Client:
        def post(self, path, body):
            if path == "/v1/vector/query":
                return {"matches": [match]}
            assert path == "/v1/ai/rerank"
            assert body["candidates"] == [json.dumps(match)]
            return {"items": []}

    service = PriceWatchService(Client(), ai=object())
    service._embedding = lambda text: [0.1, 0.2]
    service.inspect_observation(WorkOrder("test", "filter", 100), "price 90.0")
