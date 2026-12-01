# TVBox 聚合源自更新

每天自动抓取 [tvbox.clbug.com/user.php](https://tvbox.clbug.com/user.php) 的配置源列表，
**逐个真实解析内容**（必须含非空 `sites` 或 `spider` 才算可用），
筛出能用的源生成多仓文件并自动提交。TVBox 导入下方链接即可，无需手动更新。

## 生成的文件

| 文件 | 内容 |
|---|---|
| `tvbox.json` / `tvbox.txt` | 实测可用的源（推荐导入，约 30 条） |
| `tvbox_all.json` / `tvbox_all.txt` | 源站全部条目（约 100 条，含失效） |
| `update.log` | 每次更新的时间和条数 |

> 源站约 100 条里只有 30 条左右是真能用的，其余是域名过期、返回 404 或干脆不是配置文件的死链。
> 早期版本只判断「域名能不能连上」，会把死链一起收进来，导致导入后大片不可用；现已改为解析内容校验。

## TVBox 导入地址（多仓）

按可用性排序，任选一条填进 TVBox「设置 → 配置订阅 / 多仓」：

```
https://ghfast.top/https://raw.githubusercontent.com/zxm221/first_1/master/tvbox.json
```
```
https://raw.githubusercontent.com/zxm221/first_1/master/tvbox.json
```
```
https://cdn.jsdelivr.net/gh/zxm221/first_1@master/tvbox.json
```

**关于 jsDelivr 缓存**：`@master` 是分支别名，有最长 12 小时缓存，
仓库刚更新时可能仍返回旧内容。要立刻拿到最新版，用前两条（实时）。
需要固定某一版可用 `https://cdn.jsdelivr.net/gh/zxm221/first_1@<commit>/tvbox.json`。

## 导入失败（解析失败）排查

1. **入口填错**：多仓链接必须填在「配置订阅 / 多仓 / 订阅」入口；填进「配置地址」（主接口）会报解析失败。
   找不到该入口的版本不支持多仓——takagen99 版源码里没有多仓逻辑，请用 TVBoxOSC（q215613905 系）或影视仓。
2. **链接不通**：国内直连 raw.githubusercontent.com 不稳定，优先用 ghfast 前缀那条。
3. **兜底**：直接打开 `tvbox.json`，任选里面一条源 URL 填进「配置地址」，即可单源使用。

## 本地运行

```bash
python tvbox_updater.py            # 抓取 + 校验，输出有效版与全量版
python tvbox_updater.py --no-check # 跳过校验，只输出全量版
python verify_live.py              # 拉取线上 tvbox.json 并逐条实测
python recheck.py                  # 对已有 tvbox.json 做二次确认
```

## 自动更新

`.github/workflows/update-tvbox.yml`，每天 UTC 22:00（北京时间次日 06:00）运行：
抓取 → 校验 → 提交 → 清理 jsDelivr 缓存。也可在 Actions 页面手动触发。
