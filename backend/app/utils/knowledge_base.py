"""
知识库加载与检索模块
从 docs/ 目录加载 markdown 文件，基于关键词匹配为 AI 客服提供上下文。
"""

import re
from pathlib import Path
from typing import List, Optional


class Document:
    __slots__ = ("file", "title", "keywords", "body", "body_lower", "keywords_lower", "q_lines")

    def __init__(self, file: str, title: str, keywords: List[str], body: str):
        self.file = file
        self.title = title
        self.keywords = keywords
        self.body = body
        self.body_lower = body.lower()
        self.keywords_lower = [kw.lower() for kw in keywords]
        # 预提取 FAQ 问题行，加速搜索
        self.q_lines = [
            line.lower()
            for line in body.split("\n")
            if line.strip().startswith("### Q:") or line.strip().startswith("Q:")
        ]


def _parse_frontmatter(content: str) -> tuple:
    """解析 YAML frontmatter，返回 (meta_dict, body_text)"""
    meta = {}
    body = content

    if not content.startswith("---"):
        return meta, body

    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", content, re.DOTALL)
    if not match:
        return meta, body

    frontmatter_text = match.group(1)
    body = match.group(2)

    for line in frontmatter_text.split("\n"):
        line = line.strip()
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        # 列表值 [a, b, c]
        if value.startswith("[") and value.endswith("]"):
            items = value[1:-1].split(",")
            meta[key] = [item.strip().strip('"').strip("'") for item in items if item.strip()]
        else:
            meta[key] = value.strip('"').strip("'")

    return meta, body


class KnowledgeBase:
    def __init__(self, docs_dir: Optional[str] = None):
        self.documents: List[Document] = []
        if docs_dir is None:
            # 默认路径：backend/app/utils/ → 上溯到 xinghu/docs/
            docs_dir = str(Path(__file__).resolve().parent.parent.parent.parent / "docs")
        self._load(docs_dir)

    def _load(self, docs_dir: str):
        docs_path = Path(docs_dir)
        if not docs_path.exists():
            print(f"[KnowledgeBase] docs 目录不存在: {docs_dir}")
            return

        for md_file in sorted(docs_path.rglob("*.md")):
            try:
                content = md_file.read_text(encoding="utf-8")
                meta, body = _parse_frontmatter(content)
                self.documents.append(Document(
                    file=str(md_file.relative_to(docs_path)),
                    title=meta.get("title", md_file.stem),
                    keywords=meta.get("keywords", []),
                    body=body.strip(),
                ))
            except Exception as e:
                print(f"[KnowledgeBase] 加载失败 {md_file}: {e}")

        print(f"[KnowledgeBase] 已加载 {len(self.documents)} 篇文档，来源: {docs_dir}")

    def search(self, query: str, top_k: int = 3) -> List[Document]:
        """根据用户问题检索最相关的文档"""
        query_lower = query.lower().strip()
        if not query_lower:
            return []

        # 生成查询的二元组（bigram）
        bigrams = set(query_lower[i:i + 2] for i in range(max(0, len(query_lower) - 1)))

        scored = []
        for doc in self.documents:
            score = 0

            # 1. 关键词命中（权重最高）
            for kw in doc.keywords_lower:
                if kw in query_lower:
                    score += 15
                elif query_lower in kw:
                    score += 10

            # 2. 标题匹配
            title_lower = doc.title.lower()
            if query_lower in title_lower:
                score += 12
            elif title_lower in query_lower:
                score += 8

            # 3. FAQ 问题行匹配（中权重）
            for q_line in doc.q_lines:
                hits = sum(1 for bg in bigrams if bg in q_line)
                score += hits * 2

            # 4. 正文 bigram 覆盖度（低权重，兜底）
            body_hits = sum(1 for bg in bigrams if bg in doc.body_lower)
            score += body_hits

            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    def get_context(self, query: str, max_chars: int = 4000) -> str:
        """为 LLM 生成知识库上下文字符串"""
        docs = self.search(query, top_k=3)
        if not docs:
            return "（知识库中未找到与此问题相关的内容）"

        parts = []
        total = 0
        for doc in docs:
            part = f"【{doc.title}】\n{doc.body}"
            if total + len(part) > max_chars:
                remaining = max_chars - total
                if remaining > 200:
                    parts.append(part[:remaining] + "\n...(内容截断)")
                break
            parts.append(part)
            total += len(part)

        return "\n\n---\n\n".join(parts)
