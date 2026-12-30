# epub2pdf-skill

**EPUB 转 PDF 技能** — 一个让 AI Agent（Trae / Claude 等）把 EPUB 电子书转换成排版良好的 PDF 的 Skill。也可独立当作命令行工具使用。

A [Trae/Claude Skill](https://github.com/anthropics/skills) that converts EPUB e-books to well-typeset PDF via headless Chrome/Edge. Also usable as a standalone CLI.

## ✨ 特性 / Features

- 📖 按 EPUB spine 顺序合并章节，每章新起一页 / Chapters merged in spine order, each starting on a new A4 page
- 🀄 中文排版友好：CJK 衬线字体、两端对齐、首行缩进 / CJK-friendly typography (serif fonts, justified, indent)
- 🖼️ 保留原书样式与插图 / Preserves original styles and images
- 🔁 自动回退：Edge 失败自动尝试 Chrome / Automatic browser fallback (Edge → Chrome)
- 🧩 零依赖：纯 Python 标准库，无需 Calibre / pandoc / Zero dependencies — stdlib only, no Calibre needed
- ✅ 输出自校验（PDF 头 + 大小）/ Self-validates output (PDF header + size)

## 📦 安装 / Install

### 作为 Trae Skill / As a Trae Skill

```bash
# 克隆到全局技能目录 / clone into your global skills directory
git clone https://github.com/ga-ven/epub2pdf-skill.git ~/.trae-cn/skills/epub2pdf
```

### 作为 Claude Skill / As a Claude Skill

```bash
git clone https://github.com/ga-ven/epub2pdf-skill.git ~/.claude/skills/epub2pdf
```

### 环境要求 / Requirements

- Python 3.8+
- Chrome 或 Edge（自动检测）/ Chrome or Edge (auto-detected)

## 🚀 使用 / Usage

### 让 Agent 转换 / Ask your agent

> 「把这个 epub 转成 pdf」/ "Convert this epub to pdf"

### 命令行直接用 / Standalone CLI

```bash
python scripts/epub2pdf.py "book.epub"                 # 输出 book.pdf
python scripts/epub2pdf.py "book.epub" -o "out.pdf"    # 指定输出路径
python scripts/epub2pdf.py "book.epub" --keep-html     # 保留中间 HTML 便于调试
```

## ⚙️ 工作原理 / How it works

```
input.epub
   │  ① 解压 / extract
   ▼
META-INF/container.xml ──► OPF (spine 顺序 / order)
   │  ② 合并章节正文 + 注入 A4 打印 CSS / merge chapters + inject print CSS
   ▼
merged_print.html (置于 OPS 目录内，图片/CSS 相对路径保持有效 / relative paths intact)
   │  ③ Chrome/Edge --headless=new --print-to-pdf
   ▼
output.pdf  →  校验 PDF 头后拷贝到最终路径 / validated, then copied to final path
```

## 💡 实现细节 / Implementation notes

- **中文路径坑**：无头浏览器可能无法写入含中文字符的路径，脚本先输出到 ASCII 临时路径再拷贝 / Headless browsers may silently fail writing to CJK paths — output goes to an ASCII temp path first
- **子进程延迟**：打印子进程可能晚于启动器退出，脚本轮询等待文件大小稳定而非固定 sleep / The writing child may outlive the launcher — the script polls for size stability instead of a fixed sleep
- **适用范围**：面向重排版（reflowable）EPUB；固定版式 EPUB 可能渲染不完美 / Targets reflowable EPUBs; fixed-layout EPUBs may render imperfectly

## 📄 License

MIT
