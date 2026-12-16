# 全球 AI 上市公司公告监控

## 使用与维护

- 配置 `companies.csv` 按本轮确认的自然人可读公司名单整理，A 股 82、美股 130、港股 32。原消息中后两行市场标签对调，按交易场所及证券标识校正；没有扩大公司池。跨市场标的以 A 股、其次美股、最后港股优先，不重复采集同一公司在次优市场的镜像公告。A 股包括北交所标的。Modine 的 SEC 同 ticker、同发行人当前登记名称为 MODEXUS SOLUTIONS, INC.；配置保留用户指定的中文监控名并另存官方名。华虹公司在巨潮代码表简称为华虹宏力，代码仍为 688347。
- 采集与网页由 Python/静态网页实现，不需要付费数据、模型调用或常开电脑。分类规则配置 `classification.json`，上方优先命中；未识别保留在一般公告。带真实结果的 `production/archive.json` 是可直接读取的结构化历史；`site/` 下的原始预览数据不进入发布路径。
- 每天北京时间 08:07 由 GitHub Actions 尝试启动，平台可能调度延迟。A 股和港股以当地公告日期为准；美股以 SEC 的 Filing Date（美国东部）归档，Acceptance Time 如有则独立显示。定时执行回查三个自然日；手工触发选择 7 进行首次回填。接口失败与正常但找不到公告分别显示，历史记录保留。美股采用按 CIK 更新的 SEC Submissions 数据，不等夜间整市场索引。
- GitHub 仓库设置 Pages / Source 选择 GitHub Actions；在 repository secret 设置 `SEC_USER_AGENT` 为项目名和项目可联系邮箱（勿提交至仓库）。运行 Update AI disclosures 后再启用公网分享。入口 `production/index.html`，数据 `production/archive.json`；`python -m unittest discover -s tests -v` 运行本地回归。公开仓库仅包含可发布代码与公开公告，不要提交原始工作簿、个人邮箱、凭证或其他非公开数据。

[首次真实采样验收](docs/validation.md)
