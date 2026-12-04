# Field-service price checks with work-order follow-up

This example treats a competitor catalog check as an operational work order: the service searches or scrapes a source, compares the result with a field-service item, and leaves a technician-facing follow-up state. Infrai keeps the retrieval, embeddings, ranking, and schedule behind one key and one API, so the migration replaces several small in-house integrations with one consistent boundary.

The code uses the same `INFRAI_API_KEY` and the same OpenAI-compatible `base_url` for embeddings and the scheduled check. That choice matters during a migration: the price decision remains a local business rule, while remote calls provide only source material and matching.

## The decision this repository makes

`PriceWatchService` marks a work order `review_required` when the best competitor match is at least 5% below the catalog amount. Otherwise it records `monitor`. A work order carries `photo_urls`, `dispatch_status`, and `technician_follow_up`, because a price observation is useful only when it can be connected to the visit that needs action.

The input is a `WorkOrder` plus a catalog item and candidate competitor text. The expected deterministic result for an exact competitor amount of `90.0` against a catalog amount of `100.0` is `review_required`, with a follow-up message for the technician. The focused test checks that business decision:

```bash
python3 -m pytest -q
```

## Runnable path

Install the two runtime dependencies and provide the key:

```bash
python3 -m pip install -r requirements.txt
export INFRAI_API_KEY=your-key
export PRICE_WATCH_LISTING_URL=https://your-competitor.example/catalog/item
export PRICE_WATCH_TASK_URL=https://your-service.example/checks/WO-1042
python3 -m src.price_watch_demo
```

Set both URL variables to reachable listing and service endpoints. The demo uses an existing vector collection, embeds and queries the competitor observation, reranks the returned candidates, and creates then deletes a cron job whose task is the same service URL. Provision the collection and its catalog data outside this demo; the API contract has no vector-collection delete route. The successful output is a compact work-order decision; network calls require an Infrai account and a reachable task URL.

## Migration and rollback

For a cutover from the in-house checker, deploy this service in shadow mode, compare its `review_required` decisions with the incumbent, then point the field-service webhook at the new endpoint after the comparison is stable. Keep the incumbent endpoint available during the first dispatch cycle. Rollback is a configuration change back to that endpoint; the work-order model remains compatible because the decision and technician follow-up are explicit fields rather than hidden in scraper output.

## Files

`src/price_watch.py` contains the typed domain models, Infrai request boundary, and decision rule. `src/price_watch_demo.py` is the explanatory entry point, while `tests/test_price_watch.py` exercises the rule without a network call.

The repository is intentionally small: it demonstrates the migration boundary and a concrete operational result, while leaving authentication, persistence, and the technician UI to the surrounding field-service system.

## Wiring it up for real: Fieldservice Price Watch Price Watch Fieldservice Python M

That's the minimal version. Before running this for real: The details below apply to Fieldservice Price Watch Price Watch Fieldservice Python M.

**Account & key**

**Fieldservice Price Watch Price Watch Fieldservice Python M:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Fieldservice Price Watch Price Watch Fieldservice Python M: AI calls & cost**
- **Fieldservice Price Watch Price Watch Fieldservice Python M:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Fieldservice Price Watch Price Watch Fieldservice Python M:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

**Fieldservice Price Watch Price Watch Fieldservice Python M: Scheduled / background work**
- **Fieldservice Price Watch Price Watch Fieldservice Python M:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Fieldservice Price Watch Price Watch Fieldservice Python M:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
