from DrissionPage import ChromiumPage
import argparse
import csv
import json
import time


def normalize_body(body):
    """Normalize response body to python object."""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="ignore")
    if isinstance(body, str):
        body = json.loads(body)
    return body


def extract_ware_list(payload):
    """Extract wareList from different payload shapes."""
    if isinstance(payload, dict):
        data_part = payload.get("data", {})
        if isinstance(data_part, dict):
            ware_list = data_part.get("wareList", [])
            if isinstance(ware_list, list):
                return ware_list
        elif isinstance(data_part, list):
            merged = []
            for part in data_part:
                if not isinstance(part, dict):
                    continue
                ware_list = part.get("wareList", [])
                if isinstance(ware_list, list):
                    merged.extend(ware_list)
            return merged
        return []

    if isinstance(payload, list):
        merged = []
        for part in payload:
            if not isinstance(part, dict):
                continue
            ware_list = part.get("data", {}).get("wareList", [])
            if isinstance(ware_list, list):
                merged.extend(ware_list)
        return merged

    return []


def ensure_listener_ready(dp, target):
    """Ensure listener is alive for current page."""
    try:
        driver = getattr(dp.listen, "_driver", None)
        is_driver_running = bool(driver and driver.is_running)
        if dp.listen.listening and is_driver_running:
            return dp

        try:
            dp.listen.stop()
        except Exception:
            pass
        dp.listen.start(target)
        return dp
    except Exception:
        # Browser can be unexpectedly closed; recreate page and listener.
        try:
            dp.quit()
        except Exception:
            pass
        dp = ChromiumPage()
        dp.listen.start(target)
        return dp


def collect_packets_for_seconds(dp, seconds, page_items):
    """Collect matching packets within a short time window."""
    end_at = time.time() + seconds
    while time.time() < end_at:
        # Use steps() to avoid wait(timeout=...) bug in some versions.
        for packet in dp.listen.steps(timeout=1, gap=1):
            if not packet:
                continue
            try:
                data = normalize_body(packet.response.body)
            except Exception:
                continue

            ware_list = extract_ware_list(data)
            if not ware_list:
                continue

            for item in ware_list:
                sku_id = str(item.get("skuId", "")).strip()
                if not sku_id:
                    continue
                page_items[sku_id] = item


def collect_one_page_items(dp, initial_seconds=2.5, scroll_rounds=2, scroll_seconds=2):
    """
    Collect as many items as possible from one search page:
    1) capture initial async packets
    2) scroll to trigger lazy load and capture more packets
    """
    page_items = {}

    # Initial network burst
    collect_packets_for_seconds(dp, seconds=initial_seconds, page_items=page_items)

    # Trigger lazy loading several times
    for _ in range(scroll_rounds):
        try:
            dp.scroll.to_bottom()
        except Exception:
            pass
        time.sleep(1.0)
        collect_packets_for_seconds(dp, seconds=scroll_seconds, page_items=page_items)

    return page_items


def convert_item_to_row(item):
    info = ""
    floor = item.get("commentSalesFloor")
    if isinstance(floor, list) and floor:
        info = floor[0].get("text", "")

    return {
        "商品ID": str(item.get("skuId", "")).strip(),
        "商品标题": item.get("wareName", ""),
        "价格": item.get("jdPrice", ""),
        "评论数": item.get("commentFuzzy", ""),
        "店铺名称": item.get("shopName", ""),
        "是否自营": item.get("selfSupport", 0),
        "颜色": item.get("color", ""),
        "信息": info,
    }


def parse_args():
    parser = argparse.ArgumentParser(description="JD socks spider")
    parser.add_argument("--keyword", default="袜子", help="search keyword")
    parser.add_argument("--max-pages", type=int, default=10, help="max pages to crawl")
    parser.add_argument("--max-empty-pages", type=int, default=4, help="stop after consecutive empty pages")
    parser.add_argument("--initial-seconds", type=float, default=2.5, help="initial packet collecting seconds")
    parser.add_argument("--scroll-rounds", type=int, default=2, help="scroll rounds per page")
    parser.add_argument("--scroll-seconds", type=float, default=2.0, help="collecting seconds after each scroll")
    parser.add_argument("--min-page-items", type=int, default=50, help="if below this, refresh once and recollect")
    parser.add_argument("--output", default="袜子数据.csv", help="output csv file")
    return parser.parse_args()


def main():
    args = parse_args()
    keyword = args.keyword
    max_pages = args.max_pages
    max_empty_pages = args.max_empty_pages
    target = "api?appid=search-pc-java&t"

    dp = ChromiumPage()
    all_seen_sku = set()
    empty_page_streak = 0

    try:
        with open(args.output, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "商品ID",
                    "商品标题",
                    "价格",
                    "评论数",
                    "店铺名称",
                    "是否自营",
                    "颜色",
                    "信息",
                ],
            )
            writer.writeheader()

            dp = ensure_listener_ready(dp, target)

            for page in range(1, max_pages + 1):
                # JD search uses odd page numbers in URL: 1,3,5... for logical pages 1,2,3...
                url_page = page * 2 - 1
                print(f"\n========== 逻辑第{page}页 (URL page={url_page}) ==========", flush=True)
                url = f"https://search.jd.com/Search?keyword={keyword}&page={url_page}"

                dp = ensure_listener_ready(dp, target)
                dp.listen.clear()
                try:
                    dp.get(url)
                except Exception:
                    dp = ensure_listener_ready(dp, target)
                    dp.listen.clear()
                    dp.get(url)

                page_items = collect_one_page_items(
                    dp,
                    initial_seconds=args.initial_seconds,
                    scroll_rounds=args.scroll_rounds,
                    scroll_seconds=args.scroll_seconds,
                )

                # Some pages return split packets slowly; refresh once to recover.
                if len(page_items) < args.min_page_items:
                    print(
                        f"第{page}页首次捕获 {len(page_items)} 条，低于阈值 {args.min_page_items}，进行一次补抓。",
                        flush=True,
                    )
                    dp = ensure_listener_ready(dp, target)
                    dp.listen.clear()
                    dp.get(url)
                    retry_items = collect_one_page_items(
                        dp,
                        initial_seconds=args.initial_seconds,
                        scroll_rounds=args.scroll_rounds,
                        scroll_seconds=args.scroll_seconds,
                    )
                    page_items.update(retry_items)

                print(f"第{page}页捕获商品数(去重前): {len(page_items)}", flush=True)

                page_new_count = 0
                for sku_id, item in page_items.items():
                    if sku_id in all_seen_sku:
                        continue
                    all_seen_sku.add(sku_id)
                    writer.writerow(convert_item_to_row(item))
                    page_new_count += 1

                print(f"第{page}页新增写入: {page_new_count}", flush=True)
                print(f"累计写入: {len(all_seen_sku)}", flush=True)

                if page_new_count == 0:
                    empty_page_streak += 1
                else:
                    empty_page_streak = 0

                if empty_page_streak >= max_empty_pages:
                    print(f"连续{max_empty_pages}页无新增，提前结束。", flush=True)
                    break

                time.sleep(1.5)

            print(f"\n完成，总写入商品数: {len(all_seen_sku)}", flush=True)
    finally:
        dp.quit()


if __name__ == "__main__":
    main()
