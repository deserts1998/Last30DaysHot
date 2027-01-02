"""Unit tests for bilingual clustering, draft linter, and archival helper."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import clustering
import lint_drafts
import archive_drafts


class TestBilingualClustering(unittest.TestCase):
    def test_en_zh_same_story_clusters(self):
        items = [
            {"source": "hackernews", "rank": 3, "seq": 1, "title": "Microsoft Research releases TRELLIS.3 unified 3D generation model", "url": "trellis-project"},
            {"source": "telegram", "rank": 5, "seq": 2, "title": "微软研究院发布 TRELLIS.3：无 3D VAE 统一建模架构", "url": "tg-post-1"},
        ]
        clusters = clustering.build_clusters(items, ["hackernews", "telegram"])
        self.assertEqual(len(clusters), 1)
        self.assertEqual(clusters[0]["sources"], ["hackernews", "telegram"])

    def test_anthropic_sift_en_zh_clusters(self):
        items = [
            {"source": "techmeme", "rank": 1, "seq": 1, "title": "Anthropic says it mistakenly shared Claude chat titles with Sift", "url": "claude-support"},
            {"source": "telegram", "rank": 2, "seq": 2, "title": "Anthropic 承认将 Claude 聊天标题错误共享给反欺诈商 Sift", "url": "tg-post-2"},
        ]
        self.assertEqual(len(clustering.build_clusters(items)), 1)

    def test_generic_buzzwords_do_not_cluster(self):
        items = [
            {"source": "hackernews", "rank": 1, "seq": 1, "title": "New open source AI model announced", "url": "story-a"},
            {"source": "juejin", "rank": 1, "seq": 2, "title": "开源 AI 大模型发布", "url": "story-b"},
        ]
        self.assertEqual(len(clustering.build_clusters(items)), 0)

    def test_arxiv_id_clusters(self):
        items = [
            {"source": "arxiv", "rank": 1, "seq": 1, "title": "A Unified 3D Generation Model (2612.49085)", "url": "arxiv-2612-49085"},
            {"source": "telegram", "rank": 4, "seq": 2, "title": "论文速递：arXiv 2612.49085 提出显式几何场方法", "url": "tg-post-3"},
        ]
        self.assertEqual(len(clustering.build_clusters(items)), 1)


class TestDraftLinter(unittest.TestCase):
    def test_valid_toutiao_draft_passes(self):
        content = (
            "【标题】\n微软发了TRELLIS.3，3D建模真变天了吗？先别急\n\n"
            "【备选标题】\n1. 代码开源权重未放：微软TRELLIS.3到底卡在哪\n\n"
            "【摘要】\n微软研究院发布3.88B参数统一3D生成模型TRELLIS.3，去掉3D VAE支持局部编辑与零件拆解。但MIT协议目前仅覆盖推理代码，权重待审且暂不支持贴图。\n\n"
            "【正文】\n这里是干净的纯文本正文。\n资料来源：微软研究院。\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "2027-01-02-sample-toutiao.txt"
            p.write_text(content, encoding="utf-8")
            self.assertEqual(lint_drafts.lint_file(p), ([], []))

    def test_flags_title_markdown_url_and_banned_ending(self):
        bad_url = "https:" + "//test-url"
        content = f"【标题】\n这是一个明显超过三十个字符限制的测试头条号标题用来验证自动检查脚本\n\n【正文】\n**加粗** 和 {bad_url}\n你怎么看\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "2027-01-02-bad-toutiao.txt"
            p.write_text(content, encoding="utf-8")
            errors, warnings = lint_drafts.lint_file(p)
            self.assertEqual(errors, [])
            self.assertGreaterEqual(len(warnings), 4)


class TestArchiveDrafts(unittest.TestCase):
    def test_plan_archive_groups_older_months_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "2026-12-30-old-toutiao.txt").write_text("old", encoding="utf-8")
            (d / "2027-01-02-new-toutiao.txt").write_text("new", encoding="utf-8")
            moves = archive_drafts.plan_archive(d, keep_month="2027-01")
            self.assertEqual(len(moves), 1)
            self.assertEqual(moves[0][0].name, "2026-12-30-old-toutiao.txt")


if __name__ == "__main__":
    unittest.main()
