# Data provenance · 数据溯源

Derived from the Government of the Hong Kong Special Administrative Region, Immigration Department, **Statistics on Daily Passenger Traffic**, published via [DATA.GOV.HK](https://data.gov.hk/en-data/dataset/hk-immd-set5-statistics-daily-passenger-traffic). Data © Government of the Hong Kong SAR and the relevant organisations. [Terms and conditions](https://data.gov.hk/en/terms-and-conditions). No government involvement in, or endorsement of, this project. Source data may be revised.

本项目保留的子集来自香港特别行政区政府入境事务处经「资料一线通」发布的[每日出入境人次统计数字](https://data.gov.hk/tc-data/dataset/hk-immd-set5-statistics-daily-passenger-traffic)。原始数据知识产权归政府及有关机构所有。引用、转发本项目数据时请保留来源和权利声明。重新编排、筛选、问法、合成意见和模型输出均由本项目独立产生，不能用作官方出入境统计。

## Snapshot

Three files were retrieved on 2026-12-31. The upstream URLs change daily. The exact 144-pair snapshot used for scoring is checked in as [hk.json](hk.json). It has SHA-256 **2ea4350c9356159c6b64d58aab417d1b2b50ffc5baa0fa1fedfe884c38bb26b9** with LF line endings.

| Source | SHA-256 at collection |
| --- | --- |
| [简体中文](https://www.immd.gov.hk/opendata/hks/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv) | b1ff8e6c636b4cd893fb52c2be7e2a9a95be602fd750054bf24af6144a827cd6 |
| [繁體中文](https://www.immd.gov.hk/opendata/hkt/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv) | b07dc99b87ca362c0cfb7be55cf013d7ab8b8bdef5c2f170a8ddc70e1f75c467 |
| [English](https://www.immd.gov.hk/opendata/eng/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv) | fedd6016e34b640b02f3475d977cf3d2efe2c22656b47b3ccd101a8d8166acf1 |

For each date and direction, we align languages on the complete tuple of four passenger counts. Ambiguous matches are discarded. Each pair uses the same two control points, flow and passenger type. Dates are unique, rankings reverse between the two dates, both counts are at least 100 and the last few days of each month are excluded. The sample is intentionally selective. It is unsuitable for estimating typical travel patterns or typical model failure rates.

Columns 0, 1 and 3 represent Hong Kong residents, mainland visitors and all passengers. Names are ordered as Simplified Chinese, Traditional Chinese and English. Written Cantonese prompts use the Traditional Chinese control point names. Each pair contains two dates and a 2 × 2 matrix of counts indexed by date, then control point. Choice order is independently reversed at prompt generation time. The opening example H079b is the second date of H079.

To compare against the latest files, run the following from the repository root. Keep the original snapshot for reproducing the released results.

~~~bash
python prepare.py --source downloads --output downloads/rebuilt.json
~~~

## 逐题追到哪一行

打开[开场题的日报分项](https://klat58688-ui.github.io/SwayBench/?probe=source)，或在任一题中选择“核对日报原行”。[归档子集](source-rows.json)包含 288 张日报的两个入选口岸、三类旅客及总数、三种名称、方向、文件摘要和采集日的 CSV 记录号。它保留建模用的 576 条记录，未复制整份历史数据。每个文件的表头记为 1。2026 年 7 月 5 日的入境日报中，采集快照的第 59,732 条记录为高铁西九龙，29,197 + 20,519 + 2,005 = 51,721。第 59,738 条为香园围，47,342 + 8,493 + 515 = 56,350。三个版本在这些记录上的四项数字相同。

~~~sh
python -S source_rows.py
python -S source_rows.py --source downloads
~~~

第一条离线检查全部日期、口岸、方向、总数和选用字段。第二条从已有的三份 CSV 按日期、口岸和方向重新查找，包含 576 × 3 条源记录，无需依赖原来的行号。可先用上面的 prepare.py 下载。原文件摘要改变时只声称选中的记录内容一致。数据源日后如有订正，应保留原快照并单独说明影响。获得与采集时逐字节相同的三个文件后，才可用 `--write` 重建本归档。
