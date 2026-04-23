from DrissionPage import ChromiumPage
import csv
import time
import json


def parse_response_body(body):
    """Normalize response body to dict."""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="ignore")

    if isinstance(body, str):
        body = json.loads(body)

    if not isinstance(body, dict):
        raise TypeError(f"Unexpected body type: {type(body)}")

    return body


def ensure_listener_ready(dp, target):
    """Ensure listener is alive for current page."""
    driver = getattr(dp.listen, "_driver", None)
    is_driver_running = bool(driver and driver.is_running)
    if dp.listen.listening and is_driver_running:
        return

    try:
        dp.listen.stop()
    except Exception:
        pass
    dp.listen.start(target)


def wait_and_get_ware_list(dp, url, target, timeout=15, retry=3, retry_interval=2):
    """Open page and fetch wareList with retries."""
    for attempt in range(1, retry + 1):
        ensure_listener_ready(dp, target)
        dp.listen.clear()
        dp.get(url)

        try:
            resp = dp.listen.wait(timeout=timeout)
        except UnboundLocalError:
            # Workaround for some DrissionPage versions where wait() may raise
            # UnboundLocalError when listener driver state is abnormal.
            resp = False

        if not resp:
            print(f"  第{attempt}次尝试：未捕获到目标接口")
            if attempt < retry:
                time.sleep(retry_interval)
            continue

        try:
            data = parse_response_body(resp.response.body)
            ware_list = data.get("data", {}).get("wareList", [])
            if isinstance(ware_list, list):
                return ware_list
            print(f"  第{attempt}次尝试：wareList 类型异常")
        except json.JSONDecodeError as e:
            print(f"  第{attempt}次尝试：JSON 解析失败 -> {e}")
        except Exception as e:
            print(f"  第{attempt}次尝试：处理响应失败 -> {e}")

        if attempt < retry:
            time.sleep(retry_interval)

    return []


def main():
    dp = ChromiumPage()
    keyword = "键盘"
    target = "api?appid=search-pc-java&t"
    seen_sku_ids = set()  # 去重：按商品ID

    try:
        with open("键盘数据.csv", "w", encoding="utf-8-sig", newline="") as f:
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

            dp.listen.start(target)

            for page in range(1, 6):  # 抓前5页
                print(f"\n========== 第{page}页 ==========")
                url = (
                    f"https://search.jd.com/Search?"
                    f"keyword={keyword}&page={page * 2 - 1}"
                )

                ware_list = wait_and_get_ware_list(
                    dp=dp,
                    url=url,
                    target=target,
                    timeout=15,
                    retry=3,
                    retry_interval=2,
                )
                print(f"第{page}页抓到商品数: {len(ware_list)}")

                page_new_count = 0
                for item in ware_list:
                    sku_id = str(item.get("skuId", "")).strip()
                    if not sku_id:
                        continue

                    if sku_id in seen_sku_ids:
                        continue

                    seen_sku_ids.add(sku_id)

                    info = ""
                    floor = item.get("commentSalesFloor")
                    if isinstance(floor, list) and floor:
                        info = floor[0].get("text", "")

                    row = {
                        "商品ID": sku_id,
                        "商品标题": item.get("wareName", ""),
                        "价格": item.get("jdPrice", ""),
                        "评论数": item.get("commentFuzzy", ""),
                        "店铺名称": item.get("shopName", ""),
                        "是否自营": item.get("selfSupport", 0),
                        "颜色": item.get("color", ""),
                        "信息": info,
                    }
                    writer.writerow(row)
                    page_new_count += 1
                    print(row)

                print(f"第{page}页新增写入: {page_new_count}")
                time.sleep(2)

            print(f"\n去重后总写入商品数: {len(seen_sku_ids)}")
    finally:
        dp.quit()
        print("完成")


if __name__ == "__main__":
    main()
