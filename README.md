# magicrule-surge

MagicRule Surge 规则集镜像（完整规则）。

- 来源：[MagicRule](https://magicrule.pages.dev/#/c/Surge)（作者 magical404）
- 初始快照：2026-12-09，此后每周自动同步
- 内容：1,184 个规则集的「完整规则」文件，共 612,721 行
- 目录：`rules/<规则名>.list`，文件内容与来源站原样一致（含文件头的 `# NAME` / `# UPDATED`）

## 用法（Surge）

```ini
RULE-SET,https://raw.githubusercontent.com/yyyuffie/magicrule-surge/main/rules/Advertising.list,REJECT
```

把 `Advertising` 换成 `rules/` 下任意规则名即可。

## 说明

- 每周日 02:00 UTC（北京时间周日 10:00）由 GitHub Actions 自动同步：重新拉取 1,184 条完整规则的订阅链接，有变化就提交。手动触发：仓库 Actions 页 → Sync MagicRule rules → Run workflow。
- 同步脚本见 `scripts/sync.py`，链接清单见 `manifest.json`。
- 每个规则在来源站还有 DOMAIN-SET、RULE-SET、MITM 等变体，本仓库只收录「完整规则」。
- 来源站新增的规则集不会自动加入（新链接需要重新爬取）；同步任务检测到新规则时会在日志里提示。
