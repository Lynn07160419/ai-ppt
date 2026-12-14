# AI PPT

一套面向中文演示的技能，可在 Codex 和 Claude Code 中使用。可以从材料梳理大纲，按模板制作可编辑的 PPT 或网页形式的互动汇报，按批注改稿，也可以只润色逐页讲稿。适合课堂展示、文献汇报、研究汇报、方案演示和教师备课。

[下载技能包](https://github.com/Lynn07160419/ai-ppt/releases/latest/download/ai-ppt.zip) ｜ [查看技能说明](skills/ai-ppt/SKILL.md) ｜ [查看检查脚本](skills/ai-ppt/scripts/check_pptx.py)

## 安装

下载并解压 `ai-ppt.zip`，把包含 `SKILL.md` 的整个 `ai-ppt` 文件夹放入 Codex 的技能目录。默认路径为 `~/.codex/skills/ai-ppt/`。如果设置了 `CODEX_HOME`，请使用该目录下的 `skills/ai-ppt/`。已有同名技能时先保留自己的修改。

在 Claude Code 中使用时，把同一个 `ai-ppt` 文件夹放入 `~/.claude/skills/ai-ppt/`。

也可以让 Codex 直接从 GitHub 安装。

```text
请从 https://github.com/Lynn07160419/ai-ppt/tree/main/skills/ai-ppt 安装 ai-ppt 技能。
```

重新启动 Codex 后，在对话中输入 `$ai-ppt` 并说明任务。在 Claude Code 中输入 `/ai-ppt`，或直接说明要做 PPT。制作和渲染演示文稿需要当前环境提供相应工具。中文讲稿的润色原则已写入技能，另装的 `shuorenhua` 和 `identify-defensive-writing` 可以配合使用。

## 使用示例

**先看大纲**

> 用 $ai-ppt 根据这份报告准备 12 分钟的课堂展示。按事件发生的时间梳理，讲完每个案例就解释它和理论的关系。先给我详细大纲。

**根据批注修改整套 PPT**

> 用 $ai-ppt 调整这份演示。保留每页标题，把正文里的小字解释改成同级自然段。同一项措施能在一页讲清的就合并，检查其他页面有没有类似问题。

**介绍一篇论文**

> 用 $ai-ppt 准备这篇论文的课堂汇报。先讲总体结果，再分项讲各组比较。局限部分先列作者自己写的，再加一两条我的评论。

**做成网页并提交**

> 用 $ai-ppt 把这份汇报做成可离线打开的网页，只需要适配电脑。整个文件夹会提交给老师，讲稿另放。

**只改讲稿**

> 用 $ai-ppt 把逐页讲稿改得更适合现场说，检查过渡和累计时间。保留已定稿的放映画面，只同步演讲者备注。

## 单独检查 PPTX

检查脚本使用 Python 3.9 或更高版本的标准库。进入安装后的 `ai-ppt` 文件夹，运行以下命令之一。

```sh
python3 scripts/check_pptx.py "演示文稿.pptx"
python3 scripts/check_pptx.py "演示文稿.pptx" --min-px 20 --json
python3 scripts/check_pptx.py "更新备注后.pptx" --notes-only "原稿.pptx"
```

脚本按放映顺序列出需要复核的页和对象，检查标题、字号、正文样式、重复段落、模板残留、部分图片的裁切比例和媒体引用。默认最低字号是 15 px。脚本只读本地文件，不访问网络。

`--notes-only` 逐个比较解压后的文件部件。除已有备注页 XML 外的任何变化都会被列出，包括导出工具重写的元数据。退出码 0 表示检查完成，1 表示备注以外有变化，2 表示参数或文件错误。仍需查看渲染效果并在放映设备上试播媒体。

## 详细指南

- [案例组织和现场讲述](skills/ai-ppt/references/talks.md)
- [文献汇报](skills/ai-ppt/references/literature-report.md)
- [网页形式的互动汇报](skills/ai-ppt/references/web-deck.md)
- [长材料压缩与事实核对](skills/ai-ppt/references/content-check.md)
- [批注处理、版式自查和版本同步](skills/ai-ppt/references/revision.md)
- [制作、渲染和预览的通用做法](skills/ai-ppt/references/tools.md)
- [课堂教学与讨论活动](skills/ai-ppt/references/classroom.md)
- [可选的量化评测方法](skills/ai-ppt/references/quality-checks.md)

## 许可

本仓库以 [MIT 许可](LICENSE)开源，可以自由使用、修改和再分发。
