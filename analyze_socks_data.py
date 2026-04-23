import json
import math
import os
import re
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


INPUT_FILE = "袜子数据.csv"
OUTPUT_DIR = "analysis_outputs"


def safe_mkdir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def canonicalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assign stable internal names based on expected column order.
    Current spider writes 8 columns in fixed order.
    """
    expected = [
        "product_id",
        "title",
        "price_raw",
        "comments_raw",
        "shop_name",
        "is_self_support",
        "color",
        "info",
    ]
    if len(df.columns) < len(expected):
        raise ValueError("Input columns are fewer than expected.")

    mapping = {old: new for old, new in zip(df.columns[: len(expected)], expected)}
    df = df.rename(columns=mapping)
    return df


def parse_price(value) -> float:
    if pd.isna(value):
        return np.nan
    text = str(value).strip()
    m = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(m.group(1)) if m else np.nan


def parse_comment_count(value) -> int:
    if pd.isna(value):
        return 0
    text = str(value).strip().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", text)
    if not m:
        return 0
    number = float(m.group(1))
    if "亿" in text:
        number *= 100000000
    elif "万" in text:
        number *= 10000
    return int(number)


def extract_brand(title: str, shop_name: str) -> str:
    title = "" if pd.isna(title) else str(title).strip()
    shop_name = "" if pd.isna(shop_name) else str(shop_name).strip()
    title = re.sub(r"<[^>]+>", "", title)
    shop_name = re.sub(r"<[^>]+>", "", shop_name)

    first_token = title.split()[0] if title else ""
    first_token = re.sub(r"[【】\[\]（）()]", "", first_token)
    first_token = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", first_token)
    first_token = first_token[:10]
    if 1 <= len(first_token) <= 8:
        return first_token

    shop_token = shop_name.replace("旗舰店", "").replace("官方", "")
    shop_token = re.sub(r"[【】\[\]（）()]", "", shop_token)
    shop_token = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", shop_token)
    shop_token = shop_token[:10]
    return shop_token if shop_token else "未知品牌"


def keyword_match(text: str, keywords: List[str], default: str = "其他") -> str:
    t = "" if pd.isna(text) else str(text)
    for kw in keywords:
        if kw in t:
            return kw
    return default


def material_tag(text: str) -> str:
    material_keywords = [
        "100%棉",
        "纯棉",
        "全棉",
        "精梳棉",
        "棉",
        "莫代尔",
        "竹纤维",
        "羊毛",
        "锦纶",
        "聚酯",
        "氨纶",
    ]
    tag = keyword_match(text, material_keywords, default="其他/未标注")
    if tag in {"100%棉", "纯棉", "全棉", "精梳棉", "棉"}:
        return "棉类"
    return tag


def thickness_tag(text: str) -> str:
    if "加厚" in text or "厚款" in text or "保暖" in text:
        return "厚款"
    if "薄款" in text or "透气" in text or "网眼" in text:
        return "薄款"
    if "中厚" in text:
        return "中厚"
    return "常规/未标注"


def season_tag(text: str) -> str:
    if "夏" in text:
        return "夏季"
    if "冬" in text:
        return "冬季"
    if "春秋" in text:
        return "春秋"
    if "四季" in text:
        return "四季"
    return "未标注"


def sock_type_tag(text: str) -> str:
    keywords = ["船袜", "中筒", "短袜", "长筒", "堆堆袜", "运动袜", "商务袜", "隐形袜"]
    return keyword_match(text, keywords, default="其他")


def price_band(price: float) -> str:
    if pd.isna(price):
        return "未知"
    if price < 20:
        return "低价(<20)"
    if price <= 50:
        return "中端(20-50)"
    return "高价(>50)"


def score_product(row: pd.Series) -> float:
    comments_score = math.log1p(max(row["comments_count"], 0))
    price_bonus = 1.0 if row["price_band"] == "中端(20-50)" else 0.5
    self_support_bonus = 1.0 if row["is_self_support_num"] == 1 else 0.3
    cotton_bonus = 1.0 if row["material_tag"] == "棉类" else 0.4
    return (
        comments_score * 0.55
        + price_bonus * 0.15
        + self_support_bonus * 0.15
        + cotton_bonus * 0.15
    )


def configure_matplotlib() -> None:
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "Noto Sans CJK SC",
        "DejaVu Sans",
    ]


def create_plots(df: pd.DataFrame, output_dir: str) -> None:
    configure_matplotlib()

    # 1) Price distribution
    plt.figure(figsize=(8, 5))
    valid_price = df["price"].dropna()
    plt.hist(valid_price, bins=15, edgecolor="black")
    plt.title("袜子价格分布")
    plt.xlabel("价格(元)")
    plt.ylabel("商品数")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "price_distribution.png"), dpi=150)
    plt.close()

    # 2) Brand top10
    top_brand = df["brand"].value_counts().head(10).sort_values()
    plt.figure(figsize=(9, 6))
    top_brand.plot(kind="barh")
    plt.title("品牌/词头 Top10")
    plt.xlabel("商品数")
    plt.ylabel("品牌")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "brand_top10.png"), dpi=150)
    plt.close()

    # 3) Material share
    material_counts = df["material_tag"].value_counts().head(8).sort_values()
    plt.figure(figsize=(8, 5))
    material_counts.plot(kind="barh", color="#4C78A8")
    plt.title("材质标签分布")
    plt.xlabel("商品数")
    plt.ylabel("材质")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "material_distribution.png"), dpi=150)
    plt.close()

    # 4) Price vs comments
    plt.figure(figsize=(8, 5))
    plt.scatter(
        df["price"],
        df["comments_count"],
        alpha=0.6,
        s=30,
        c=np.where(df["is_self_support_num"] == 1, "#F58518", "#54A24B"),
    )
    plt.title("价格 vs 评论数")
    plt.xlabel("价格(元)")
    plt.ylabel("评论数(标准化后)")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "price_vs_comments.png"), dpi=150)
    plt.close()


def build_summary(df: pd.DataFrame) -> Dict:
    total_products = int(len(df))
    price_stats = {
        "min": float(df["price"].min()),
        "p25": float(df["price"].quantile(0.25)),
        "median": float(df["price"].median()),
        "p75": float(df["price"].quantile(0.75)),
        "max": float(df["price"].max()),
        "mean": float(df["price"].mean()),
    }
    band_share = (df["price_band"].value_counts(normalize=True) * 100).round(2).to_dict()

    brand_counts = df["brand"].value_counts()
    cr3 = float((brand_counts.head(3).sum() / total_products) * 100)
    cr5 = float((brand_counts.head(5).sum() / total_products) * 100)

    material_share = (df["material_tag"].value_counts(normalize=True) * 100).round(2).to_dict()
    type_share = (df["sock_type_tag"].value_counts(normalize=True) * 100).round(2).to_dict()

    hot_top = (
        df.sort_values("hot_score", ascending=False)
        .head(10)[
            [
                "product_id",
                "title",
                "price",
                "comments_count",
                "shop_name",
                "is_self_support_num",
                "material_tag",
                "price_band",
                "hot_score",
            ]
        ]
        .to_dict(orient="records")
    )

    candidate = df[
        (df["price_band"] == "中端(20-50)")
        & (df["material_tag"] == "棉类")
        & (df["comments_count"] > 0)
    ].copy()
    if candidate.empty:
        candidate = df.copy()
    chosen = candidate.sort_values("hot_score", ascending=False).head(1).to_dict(orient="records")
    chosen_product = chosen[0] if chosen else {}

    return {
        "total_products": total_products,
        "price_stats": price_stats,
        "price_band_share_pct": band_share,
        "brand_cr3_pct": round(cr3, 2),
        "brand_cr5_pct": round(cr5, 2),
        "material_share_pct": material_share,
        "sock_type_share_pct": type_share,
        "hot_top10": hot_top,
        "chosen_product": chosen_product,
    }


def write_markdown_report(summary: Dict, output_dir: str) -> None:
    chosen = summary.get("chosen_product", {})
    lines = [
        "# 京东袜子商品分析报告",
        "",
        f"- 样本量（去重后）: {summary['total_products']}",
        "",
        "## 1. 价格分布",
        f"- 平均价: {summary['price_stats']['mean']:.2f} 元",
        f"- 中位数: {summary['price_stats']['median']:.2f} 元",
        f"- 25%-75% 分位: {summary['price_stats']['p25']:.2f} ~ {summary['price_stats']['p75']:.2f} 元",
        f"- 区间占比: {summary['price_band_share_pct']}",
        "",
        "## 2. 品牌集中度",
        f"- CR3: {summary['brand_cr3_pct']:.2f}%",
        f"- CR5: {summary['brand_cr5_pct']:.2f}%",
        "- 说明：集中度越高，头部品牌越强势。",
        "",
        "## 3. 用户反馈与爆款",
        "- 使用评论数（标准化）+价格带+自营属性+材质标签计算热度评分。",
        "- 详见 hot_products_top10.csv。",
        "",
        "## 4. 属性偏好",
        f"- 材质占比: {summary['material_share_pct']}",
        f"- 类型占比: {summary['sock_type_share_pct']}",
        "",
        "## 5. 如果我买袜子会选哪一款",
    ]
    if chosen:
        lines += [
            f"- 推荐商品ID: {chosen.get('product_id', '')}",
            f"- 标题: {chosen.get('title', '')}",
            f"- 价格: {chosen.get('price', '')} 元",
            f"- 评论数: {chosen.get('comments_count', '')}",
            f"- 店铺: {chosen.get('shop_name', '')}",
            f"- 推荐理由: 位于中端价格带，评论反馈较高，材质偏棉类，兼顾舒适与性价比。",
        ]
    else:
        lines += ["- 当前样本不足以稳定推荐，建议扩大抓取页数后复评。"]

    with open(os.path.join(output_dir, "analysis_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main() -> None:
    safe_mkdir(OUTPUT_DIR)
    df = pd.read_csv(INPUT_FILE, encoding="utf-8-sig")
    df = canonicalize_columns(df)

    # core cleaning
    df["product_id"] = df["product_id"].astype(str).str.strip()
    df = df.drop_duplicates(subset=["product_id"]).copy()
    df["price"] = df["price_raw"].apply(parse_price)
    df["comments_count"] = df["comments_raw"].apply(parse_comment_count)
    df["is_self_support_num"] = pd.to_numeric(df["is_self_support"], errors="coerce").fillna(0).astype(int)

    df["title"] = df["title"].fillna("").astype(str)
    df["shop_name"] = df["shop_name"].fillna("").astype(str)
    df["info"] = df["info"].fillna("").astype(str)
    df["color"] = df["color"].fillna("").astype(str)

    df["full_text"] = df["title"] + " " + df["info"] + " " + df["color"]
    df["brand"] = df.apply(lambda r: extract_brand(r["title"], r["shop_name"]), axis=1)
    df["material_tag"] = df["full_text"].apply(material_tag)
    df["thickness_tag"] = df["full_text"].apply(thickness_tag)
    df["season_tag"] = df["full_text"].apply(season_tag)
    df["sock_type_tag"] = df["full_text"].apply(sock_type_tag)
    df["price_band"] = df["price"].apply(price_band)
    df["hot_score"] = df.apply(score_product, axis=1)

    # outputs
    cleaned_cols = [
        "product_id",
        "title",
        "price",
        "comments_count",
        "shop_name",
        "is_self_support_num",
        "brand",
        "material_tag",
        "thickness_tag",
        "season_tag",
        "sock_type_tag",
        "price_band",
        "hot_score",
    ]
    df[cleaned_cols].to_csv(
        os.path.join(OUTPUT_DIR, "socks_cleaned_data.csv"),
        index=False,
        encoding="utf-8-sig",
    )

    hot_top10 = df.sort_values("hot_score", ascending=False).head(10)
    hot_top10[cleaned_cols].to_csv(
        os.path.join(OUTPUT_DIR, "hot_products_top10.csv"),
        index=False,
        encoding="utf-8-sig",
    )

    create_plots(df, OUTPUT_DIR)
    summary = build_summary(df)
    with open(os.path.join(OUTPUT_DIR, "analysis_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    write_markdown_report(summary, OUTPUT_DIR)

    print(f"分析完成，输出目录: {OUTPUT_DIR}")
    print(f"样本量: {summary['total_products']}")
    print(f"价格中位数: {summary['price_stats']['median']:.2f}")
    print(f"品牌CR3/CR5: {summary['brand_cr3_pct']}% / {summary['brand_cr5_pct']}%")
    chosen = summary.get("chosen_product", {})
    if chosen:
        print(f"推荐商品ID: {chosen.get('product_id', '')}")


if __name__ == "__main__":
    main()
