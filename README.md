# magicrule-surge

MagicRule Surge 规则集镜像（完整规则）。

- 来源：[MagicRule](https://magicrule.pages.dev/#/c/Surge)（作者 magical404）
- 快照日期：2026-12-09
- 内容：1,184 个规则集的「完整规则」文件，共 612,721 行
- 目录：`rules/<规则名>.list`，文件内容与来源站原样一致（含文件头的 `# NAME` / `# UPDATED`）

## 用法（Surge）

```ini
RULE-SET,https://raw.githubusercontent.com/yyyuffie/magicrule-surge/main/rules/Advertising.list,REJECT
```

把 `Advertising` 换成 `rules/` 下任意规则名即可。

## 说明

- 这是一份静态快照，不会自动跟随来源站更新；需要同步时重新抓取。
- 每个规则在来源站还有 DOMAIN-SET、RULE-SET、MITM 等变体，本仓库只收录「完整规则」。
