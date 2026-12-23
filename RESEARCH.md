# 调研记录（RESEARCH）

来源：公开介绍/对比文章与各项目公开文档，只学思路，代码全部自己写，未复制任何开源代码。

## 搜了谁、抽了什么
| 软件 | 抽取的思路 |
|---|---|
| AFFiNE | 文档+Edgeless 白板+数据库一体、本地优先 → 本项目三合一形态 |
| Notion | 块编辑、关系数据库多视图、@提及反链 → 数据库表+反链概念 |
| Obsidian | 本地 Markdown 文件夹、[[双链]]反链、Canvas、插件 → 双链语法与本地文件导出 |
| Logseq | 大纲块引用、双链图谱、白板、本地 md → 白板+双链组合 |
| SiYuan 思源 | 块级引用、数据库、SQL 查询 → 表筛选/排序的查询思路 |
| AppFlowy | Notion 式页面+数据库看板日历 → 页面+表并存的布局 |

## 落地了什么（v1.0.0）
- Markdown 文档增删改查、文件夹/标签、本地 JSON 原子写（数据在 ~/.puppy-wiki）
- 全文搜索：中文 bigram + 英文词倒排，BM25 简化打分，标题加权
- [[标题]] 双链解析、反链查询
- 白板便签（id/文本/x/y/颜色）+ 便签连线（from-to），GUI Canvas 绘制
- 简单数据库表：建表字段、加行、筛选条件、排序
- 导入 md、导出 md、导出 zip（文档 md + 白板/表 JSON + manifest）
- 三栏 GUI + 完整 CLI 子命令 + demo

## 没做什么及理由
- 实时多人协作 / 云同步：需要服务器与账号体系，违背本地优先定位，v1 不做。
- 插件市场：纯标准库单文件分发下做插件系统成本高、风险大，v1 不做。
- 关系 rollup / 多视图（看板/日历）：v1 表只做筛选排序，多视图留待后续。
- 图谱可视化高级版：只做了反链列表与白板连线绘制，力导向图谱未做（纯标准库限制）。
- 所见即所得块编辑：tkinter 文本控件做富文本块编辑不现实，v1 为 Markdown 纯文本编辑。

## 本轮调研（v1.1.0，2026-12-22 每日轮换）

来源：网络公开介绍/对比/更新日志与 GitHub 项目页，只学思路，代码全部自己写，未复制任何开源代码（Logseq/Joplin/Wiki.js/思源为 AGPL、BookStack/AFFiNE 客户端 MIT、Outline BSL、Obsidian/Notion 专有——均只学功能思路，不取代码）。

### 搜了谁、抽了什么
| 软件 | 本轮抽取的思路 |
|---|---|
| Obsidian（1.15/1.16 更新） | 搜索相关性排序与筛选、默认模板、标签重命名、Bases 表格化、CLI |
| Notion | 模板体系、数据库多视图、页面导出 HTML/Markdown |
| Logseq（含 GitHub 统计工具） | 双链图谱、断链校验、孤儿/枢纽统计、每日笔记 |
| MediaWiki | 修订历史+diff 对比、红链（断链）、分类、模板 |
| 思源 SiYuan | 导出 HTML/PDF/Word、反向链接面板、大纲 |
| AFFiNE | 文档+白板一体、单文档导出 HTML/Markdown |
| Joplin | 版本历史、标签笔记本、Markdown 导出、E2EE（未学） |
| Kite（GitHub，MIT） | 模板变量 {{title}}/{{date}}、版本恢复、导出静态站、回收站 |
| ForkLeaf（GitHub） | 反链按引用行展示、离线搜索、版本历史 |
| Offidia / TiddlyWiki | 单文件 wiki、版本历史、模板、回收站 |
| git-wiki（GitHub） | 静态站发布、红链自动建页、TOC、搜索 |
| BookStack / Outline / Wiki.js | 层级组织、Git 同步版本、权限（团队向，未学） |

### 落地了什么（v1.1.0，挑现有缺口 5 项）
1. 版本历史：改动自动快照（上限 20 版/篇）、unified diff、恢复且恢复可撤销。
2. 文档模板：4 内置 + 自建，4 个变量，未知变量原样保留不求值（防模板注入）。
3. 静态 HTML 导出：目录+每篇一页、双链互跳、断链标红、反链页脚、prefers-color-scheme 深浅；转义防 XSS、净化防穿越、重名去重。
4. 搜索增强：tag:/folder:/title:/-排除/"精确短语" + 命中行摘要，BM25 不变。
5. 链接健康与统计：断链/孤儿/枢纽、字数/标签统计、标签全库重命名、反链引用行上下文。
另修复 zip 文件夹压平/同名覆盖/路径穿越，导入 10MB 上限；GUI 分组按钮+模板/历史/导出入口+统计页签+深浅切换。

### 没做什么及理由
- Bases 式「笔记即表格行」/关系 rollup/多视图：数据模型要大改，留待后续轮次评估。
- 实时协作/云同步/E2EE/权限：需服务器与账号，违背本地优先，不做。
- 插件市场、力导向图谱、所见即所得块编辑：纯标准库+tkinter 成本过高，本轮不做。
- 回收站（Kite/Offidia 的 30 天保留）：本轮先用版本历史兜底误改，误删恢复留待下一轮。
- PDF/Word 导出、数学公式/Mermaid 渲染：无第三方库时质量难保证，HTML 导出先行。

## 本轮调研（v1.2.0，2026-12-23 早轮）
来源：网络榜单/对比（toolworthy/ossalt/cloudspress/pickopensource 等）与 GitHub 项目页（joplin/logseq/Trilium/foam/silverbullet/AFFiNE），只学思路自写，未复制代码；AGPL 项目（Joplin/Logseq/思源/Trilium）只学功能不取代码。不学广告/弹窗/捆绑。
| 软件 | 学了什么 |
|---|---|
| Joplin（GitHub laurent22/joplin + 官网 trash 说明） | 删除入回收站、恢复回原位置 → 本轮回收站恢复/彻底删/清空 |
| Obsidian（+Trash Explorer 插件） | .trash 回收站、置顶/收藏、graph view、本地图谱 depth → 置顶 + 图谱数据/局部邻居 |
| Logseq（GitHub logseq/logseq） | 双链图谱、每日日志入口 → 图谱节点度数与邻居查询 |
| TriliumNext/Trilium、Foam、SilverBullet | 深层级/克隆、VSCode 双链图谱、Markdown 文件夹发布 → 复制文档与图谱导出思路（层级克隆未做） |
| AFFiNE / AppFlowy / 思源 / Anytype / Notion | 文档+白板+数据库一体、对象/关系（已有三合一，本轮未扩模型） |
落地：回收站、置顶/复制/最近、graph 数据。没做：力导向图谱绘制、实时协作/云同步/E2EE、插件市场、所见即所得（理由同前轮）。安卓：未推进（仍桌面 tkinter，APK 需 GitHub Actions 打包链，未在本轮建立）。

## v1.3 调研（2026-12-23 助手五C组：理解任意代码/文档）
真实搜索：Understand Anything codebase、codebase knowledge graph Repomix Aider Sourcegraph。
- Understand Anything（Egonex-AI/Lum1104，MIT）：多 agent 扫描建文件/函数/类/依赖
  知识图谱、交互仪表盘、自然语言问答、增量分析 → 落地：扫描+大纲+依赖边+
  问答定位原文。没做：多 agent LLM 分析、力导向图谱仪表盘（无模型/纯 tkinter 成本）。
- Aider repo-map：tree-sitter 抽定义/引用、PageRank 排名、token 预算
  → 落地：定义抽取+被引用数参与阅读路线排序。没做：tree-sitter 多语言精确解析
  （Python 用 ast，其他语言正则启发式，诚实标注）。
- Repomix：整仓打包成 AI 友好文件、--compress 只留声明 → 落地：大纲即压缩视图。
  没做：整仓打包导出（已有 zip/HTML 导出）。
- Sourcegraph/CodeGraph/Serena：符号图/精确导航/MCP → 落地：依赖边与出处行号。
  没做：LSP 精确跳转、跨仓索引、MCP 服务。
诚实：结构化抽取+检索定位，无大模型不生成讲解、不冒充语义理解。不学广告会员。
