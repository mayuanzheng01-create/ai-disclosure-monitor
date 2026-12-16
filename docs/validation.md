# 首次验收｜2026-12-16

12 月 9–15 日对全量名单实际采集，按各地官方披露日归档。

| 市场 | 公司 | 去重后公告 |
| --- | ---: | ---: |
| A 股 | 82 | 206 |
| 港股 | 32 | 49 |
| 美股 | 130 | 398 |
| 合计 | 244 | 653 |

- 巨潮逐证券核对代码和发行人标识，逐发行人分页采集。抽查[海光信息公告](https://static.cninfo.com.cn/finalpage/2026-12-15/1225725460.PDF)。
- 披露易中英文同期抽取结果按发行人和发布时间核对，共 49 条一致。抽查[微创机器人](https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1215/2026121501474_c.pdf)。
- 美股按 SEC CIK 采集。12 月 9 日日索引与 Submissions 的目标 accession 对照：117 同时存在，0 缺失，0 多余。抽查[小鹏汽车 Form 4](https://www.sec.gov/Archives/edgar/data/1810997/000119312526496766/0001193125-26-496766-index.htm)。
- [首次 GitHub Actions](https://github.com/mayuanzheng01-create/ai-disclosure-monitor/actions/runs/49738417938)完成实采、测试、保存与发布；[正式网页](https://mayuanzheng01-create.github.io/ai-disclosure-monitor/)和[公开 JSON](https://mayuanzheng01-create.github.io/ai-disclosure-monitor/archive.json)实测可读，三地七天状态均正常。

复验：配置项目联系方式 `SEC_USER_AGENT` 后执行 `python collect.py --days 7` 与 `python verify.py`。历史复查用 `--date YYYY-MM-DD`；可另加 `--market CN|HK|US`。正常响应不等于穷尽；公告分类及无摘要时的判断以官方原文为准。
