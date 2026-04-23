# 京东袜子商品爬取与电商分析

这个项目用于完成「爬虫 + 数据分析」面试任务，目标是：

1. 使用京东搜索页抓取“袜子”商品数据（多页）
2. 对商品数据进行清洗与结构化
3. 从电商视角输出分析结论与可视化
4. 回答“如果买袜子会选哪一款，为什么”

---

## 项目结构

```text
.
├── jd_socks_spider.py           # 袜子数据爬虫（默认10页）
├── jd_keyboard_spider.py        # 键盘爬虫（历史尝试）
├── analyze_socks_data.py        # 数据清洗 + 分析 + 图表生成
├── 袜子数据.csv                  # 爬虫原始输出
├── 键盘数据.csv                  # 历史数据
└── analysis_outputs/            # 分析结果目录
    ├── socks_cleaned_data.csv
    ├── hot_products_top10.csv
    ├── analysis_summary.json
    ├── analysis_report.md
    ├── price_distribution.png
    ├── brand_top10.png
    ├── material_distribution.png
    └── price_vs_comments.png
```

---

## 环境要求

- Python 3.8+
- 本地可启动 Chrome/Chromium（DrissionPage 使用）

安装依赖：

```bash
pip install DrissionPage pandas matplotlib numpy
```

---

## 快速开始

### 1) 运行爬虫（抓取“袜子”）

默认抓取 10 页：

```bash
python jd_socks_spider.py
```

可选参数（示例）：

```bash
python jd_socks_spider.py --keyword 袜子 --max-pages 10 --max-empty-pages 4
```

说明：

- 京东搜索 URL 的 `page` 参数是奇数递增（`1,3,5...`），对应逻辑页 `1,2,3...`
- 脚本内已做：
  - 商品去重（按 `skuId`）
  - 异常重试
  - 监听恢复与掉线重连
  - 分页增量写入

输出文件：`袜子数据.csv`

---

### 2) 运行分析

```bash
python analyze_socks_data.py
```

输出目录：`analysis_outputs/`

核心产物：

- `socks_cleaned_data.csv`：清洗后的结构化数据
- `hot_products_top10.csv`：热度 Top10 商品
- `analysis_report.md`：一页分析结论
- `*.png`：可视化图表

---

## 数据清洗规则（摘要）

- 价格标准化：从文本中提取数值（如 `39.9`）
- 评论数标准化：支持 `万+ / 亿+` 转换为整数
- 去重：按 `product_id` 去重
- 标签抽取：
  - 材质（棉类/莫代尔/竹纤维等）
  - 厚薄（薄款/厚款/常规）
  - 季节（夏季/冬季/春秋/四季）
  - 类型（中筒/短袜/船袜/运动袜等）
- 价格分层：
  - 低价 `<20`
  - 中端 `20-50`
  - 高价 `>50`

---

## 分析框架（电商视角）

1. 价格分布：识别主流消费带
2. 品牌集中度：使用 CR3 / CR5 判断头部集中情况
3. 用户反馈与爆款：结合评论规模、价格带、自营属性、材质标签构建热度评分
4. 属性偏好：材质、厚薄、季节、类型占比

---

## 示例结论（当前样本）

- 去重后样本量：83
- 价格中位数：39.90 元
- 主流价格带：20-50 元（占比约 72%）
- 材质上：棉类占主导
- 品牌集中度：有头部，但未出现极端垄断

“如果买袜子会选哪一款”建议：

- 优先中端价格带（20-50）+ 高评论反馈 + 棉类材质 + 自营/头部品牌
- 原因：在舒适性、性价比、履约稳定性之间更平衡

---

## 常见问题

1. **终端中文乱码**
  - 常见于 Windows 控制台编码，与 CSV/图表结果无关
  - 建议用 Excel 或支持 UTF-8 的编辑器查看数据文件
2. **为什么 URL 页码是 1,3,5...**
  - 京东搜索参数机制如此，脚本已按逻辑页递增处理，不是漏爬
3. **为什么“尽量多页”仍会增长有限**
  - 搜索结果存在重复、同款多变体、算法重排，去重后新增会下降

---

## 合规说明

本项目仅用于学习与面试演示。请遵守目标网站服务条款、robots 协议和当地法律法规，合理控制抓取频率，避免对目标站点造成不必要压力。