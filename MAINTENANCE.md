# 主页目录维护

主页只同步本账号的公开仓库。删除、转为私有、被 GitHub 禁用的仓库会从下一次生成的目录和快速入口移除；新仓库进入“待分类”。归档仓库保留并标注“已归档”。主页仓库本身不进入目录。

## 手动刷新

打开本仓库的 **Actions → Sync profile repositories → Run workflow → Run workflow**。

工作流每天 UTC 20:23 执行（墨尔本夏令时次日 07:23，冬令时次日 06:23），GitHub 调度可能延迟。目录没有变化时不会创建提交。公开仓库长期没有活动时，GitHub 可能暂停定时任务；可在 Actions 中重新启用。

## 调整分类和快速入口

编辑 `profile-config.json`：

- 在 `repositories` 中修改对应仓库的 `category`，取值须在 `categories` 中。仓库 ID 保持不变，改名后仍可识别原分类。
- 新仓库先在“待分类”显示。要固定分类，可添加 `{ "id": 仓库数字ID, "name": "仓库名", "category": "现有分类名" }`；数字 ID 可从 `https://api.github.com/repos/zliu18/仓库名` 的 `id` 字段读取。
- `quick_links` 控制快速入口；不存在或私有的入口自动隐藏。
- `exclude` 控制不显示的仓库名称。

保存配置后会自动同步。README 中两个 `START/END` 标记区间由程序维护，修改分类请改配置；个人介绍和标记之外的内容可以自由编辑。

## 权限与失败处理

使用 GitHub 自动提供的 `GITHUB_TOKEN`，无需个人 Token 或新增 Secret。工作流只授予当前主页仓库 `contents: write`，通过公开用户仓库列表读取数据。

所有分页成功后才生成 README。网络错误、无效配置或缺失标记都会令任务失败，保留旧 README；并发提交导致推送冲突时不会强制覆盖，稍后重新运行即可。

脚本、配置和固定版本的 checkout 工作流均保存在本仓库。脚本只依赖 Python 标准库。

## 本地验证

```bash
python3 -m unittest discover -s tests -v
python3 scripts/sync_profile.py
```

也可使用 `--repos-json 文件.json` 读取脱敏的 GitHub 仓库 API 响应夹具，并用 `--check` 检查 README 是否需要更新而不写入。
