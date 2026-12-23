# 更新日志

## v1.3.0（2026-12-23 助手五C组）
- 文档/代码库理解（对标 Understand Anything/Aider repo-map/Repomix/Sourcegraph，
  独立模块 wikicore/understand.py）：目录扫描（忽略 .git/__pycache__/node_modules、
  大小上限、二进制跳过）、结构大纲（Python ast 类/函数/导入、Markdown 标题、
  其他语言正则定义）、关键概念抽取（标题/定义加权）、问答式检索定位原文出处
  （文件:行号+上下文，无命中诚实不编造）、依赖边（内部/外部）、阅读路线
  （README/入口/被引用多优先）。CLI: python -m wikicore.understand
  scan/outline/concepts/ask/route/deps/gui。
- 测试 35 → 47（新增 test_understand_c.py 12 个），全过；对本仓库 CLI 自我使用通过。
## v1.2.0
- 回收站：删除先入回收站（学 Joplin/Obsidian trash），可恢复原 id、彻底删单篇、清空；旧数据无 trash 字段自动兼容。
- 置顶/复制/最近：pin 置顶排列表首位（GUI 📌 标记）、duplicate 复制文档、recent 最近更新。
- 双链图谱数据：graph 全库或以某篇为中心 depth 跳邻居（节点度/文件夹/标签/置顶+边，学 Obsidian/Logseq graph 的数据层；力导向绘制仍未做）。
- 测试 30 → 35 个，全过；CLI 自我使用（建/置顶/图谱/删/回收站/恢复）与 Xvfb GUI 启动冒烟通过。
## v1.1.0
- 版本历史：改动自动快照（每篇上限 20 版）、diff 查看、恢复任意版且恢复可撤销（学 MediaWiki/Kite/Joplin）。
- 文档模板：4 个内置模板 + 自建模板，{{title}}/{{date}}/{{time}}/{{datetime}} 变量，未知变量不求值（学 Obsidian/Notion/Kite）。
- 静态 HTML 导出：整库站点、双链互跳、断链标红、反链页脚、深浅自适应；全程转义防 XSS、文件名净化防路径穿越（学思源/AFFiNE/git-wiki）。
- 搜索增强：tag:/folder:/title:/-排除/"短语" 操作符 + 命中行摘要（学 Obsidian 搜索筛选与相关性）。
- 链接健康与统计：断链/孤儿/枢纽、字数与标签统计、全库标签重命名、反链引用行上下文（学 MediaWiki 红链、Logseq 统计、ForkLeaf 行级反链、Obsidian 标签重命名）。
- 修复：zip 导出文件夹层级被压平、同名文档互相覆盖、标题含 ../ 的路径穿越隐患；导入 Markdown 加 10MB 上限。
- GUI：按钮按文档/历史/导出分组、模板新建、历史窗口（diff+恢复）、HTML/Zip 导出、统计/健康页签、深浅主题切换。
- 测试 13 → 30 个，全过；旧 v1.0 数据兼容（无 history/templates 字段自动补齐）。

## v1.0.0
- 小狗知识库首版：本地 Markdown 文档+双链+白板+简单数据库表三合一（无广告）。
- 本地优先、无广告无会员无弹窗、纯标准库 + tkinter 中文界面。
- 含 CLI 子命令、demo 演示与单元测试；调研与短板见 RESEARCH.md。
