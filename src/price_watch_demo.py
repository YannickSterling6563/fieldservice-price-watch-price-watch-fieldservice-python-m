import os

from src.price_watch import InfraiHTTP, PriceWatchService, WorkOrder


def main() -> None:
    listing_url = os.environ["PRICE_WATCH_LISTING_URL"]
    task_url = os.environ["PRICE_WATCH_TASK_URL"]
    service = PriceWatchService(InfraiHTTP())
    item = {"sku": "HVAC-FILTER-20X25", "description": "20 by 25 inch HVAC replacement filter"}
    order = WorkOrder("WO-1042", item["sku"], 100.0, ["https://example.test/photos/wo-1042.jpg"])
    listing = service.scrape_listing(listing_url)
    decision = service.inspect_observation(order, listing or "HVAC replacement filter listed by competitor at 90.0")
    job_id = service.schedule_check(task_url)
    try:
        print({"work_order": order.work_order_id, "status": decision.status, "follow_up": order.technician_follow_up, "job_id": job_id})
    finally:
        service.cancel_check(job_id)


if __name__ == "__main__":
    main()
