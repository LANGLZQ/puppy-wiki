# 🐶 小狗知识库 (puppy-wiki) v1.3.0

本地优先的知识库：Markdown 文档、[[双向链接]]与反链、白板便签、简单数据库表，三合一。无广告、无会员、无弹窗，纯标准库 + tkinter，数据只存你自己电脑（默认 `~/.puppy-wiki/`）。

## 功能
- 文档增删改查、文件夹、标签
- 全文搜索：中文 bigram + 英文词，BM25 简化打分排序（标题加权）
- [[标题]] 双链解析与反链查询
- 白板便签：位置/颜色/连线
- 简单数据库表：建表、加行、筛选（= != > < >= <= contains）、排序
- 导入 Markdown、导出 Markdown、导出 zip 备份（文档+白板+表+模板 JSON）
- **版本历史（v1.1）**：每次改动自动留快照（每篇最多 20 版），可看 diff、恢复任意版（恢复本身也可撤销）
- **文档模板（v1.1）**：内置每日笔记/会议纪要/读书笔记/项目计划 + 自建模板，支持 `{{title}} {{date}} {{time}} {{datetime}}` 变量
- **静态 HTML 导出（v1.1）**：整库导出为可离线浏览的站点（目录页+每篇一页、双链互跳、断链标红、页脚反链、深浅色自适应）
- **搜索增强（v1.1）**：操作符 `tag:` `folder:` `title:` `-排除词` `"精确短语"`，结果带命中行摘要
- **链接健康与统计（v1.1）**：断链/孤儿文档/枢纽排行、字数标签统计、全库标签重命名；反链带引用行上下文
- **回收站/置顶/图谱（v1.2）**：删除先入回收站可恢复、pin 置顶排首位、duplicate 复制、recent 最近、graph 双链图谱数据（全库/中心 depth 跳）
- 本地 JSON 原子写，不怕写一半断电

## 用法
```bash
python puppy_wiki.py            # 开 GUI（三栏：列表+搜索 / 编辑 / 标签·反链·白板·表格）
python puppy_wiki.py demo       # 端到端演示（临时目录）
python puppy_wiki.py add "标题" --content "正文 [[另一篇]]" --folder 学习 --tags 编程,笔记
python puppy_wiki.py search 数据分析
python puppy_wiki.py backlinks 另一篇
python puppy_wiki.py export-zip backup.zip
python puppy_wiki.py history 标题 && python puppy_wiki.py restore 标题 1   # 历史/恢复
python puppy_wiki.py templates && python puppy_wiki.py new-from-template 会议纪要 周会
python puppy_wiki.py export-html ./site     # 静态 HTML 站点
python puppy_wiki.py search 'tag:编程 python -新闻'   # 搜索操作符
python puppy_wiki.py health && python puppy_wiki.py stats && python puppy_wiki.py rename-tag 旧 新
python puppy_wiki.py pin 标题 && python puppy_wiki.py graph 标题 --depth 2   # 置顶/局部图谱
python puppy_wiki.py delete 标题 && python puppy_wiki.py trash && python puppy_wiki.py trash-restore 标题
python puppy_wiki.py --help     # 全部子命令
python puppy_wiki.py --data-dir /path/to/data list   # 指定数据目录
```

## 测试
```bash
python -m unittest discover -s tests -v
```

## 诚实短板（v1.2）
无实时多人协作/云同步/插件市场/关系 rollup/力导向图谱绘制（v1.2 只有图谱数据/局部邻居）；编辑器是纯文本 Markdown（无所见即所得）；白板 GUI 以查看为主，增删便签走 CLI；历史快照只存全文（无增量 diff 存储，大文档占空间）；HTML 导出是 Markdown 子集（无表格/图片嵌入/数学公式渲染）；模板变量只有 4 个。详见 RESEARCH.md。

## 理解任意代码/文档（v1.3）
`python -m wikicore.understand scan|outline|concepts|route|deps <目录>`、
`ask <目录> "问题"`（定位原文出处 文件:行号）、`gui`。抽取式理解，无大模型不冒充讲解。
