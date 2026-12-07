from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from github_trending_daily.models import (
    InterestMatch,
    ProjectBrief,
    RepositoryDetails,
    TrendingRepository,
)
from github_trending_daily.render import render_email_html, render_markdown
from github_trending_daily.summarize import fallback_brief
from github_trending_daily.trending import parse_trending, trending_url


FIXTURE = Path(__file__).parent / "fixtures" / "trending.html"


class TrendingParserTests(unittest.TestCase):
    def test_parses_repository_fields(self) -> None:
        repositories = parse_trending(FIXTURE.read_text(encoding="utf-8"))

        self.assertEqual(2, len(repositories))
        first = repositories[0]
        self.assertEqual("octocat/hello-world", first.full_name)
        self.assertEqual("Python", first.language)
        self.assertEqual(12_345, first.total_stars)
        self.assertEqual(678, first.forks)
        self.assertEqual(234, first.stars_today)
        self.assertEqual(1, first.rank)

    def test_builds_language_url(self) -> None:
        self.assertEqual(
            "https://github.com/trending/python?since=daily",
            trending_url("Python"),
        )

    def test_fallback_and_render(self) -> None:
        repo = parse_trending(FIXTURE.read_text(encoding="utf-8"))[0]
        details = RepositoryDetails(topics=["example"], license_name="MIT")
        brief = fallback_brief(repo, details)

        report = render_markdown(date(2026, 7, 23), [(repo, details, brief)])

        self.assertIn("# GitHub Trending ACG 日报 · 2026-07-23", report)
        self.assertIn("[octocat/hello-world]", report)
        self.assertIn("今日 +234", report)
        self.assertIn("约 3 分钟读完", report)
        self.assertIn("今天只看这 1 个", report)

        html = render_email_html(date(2026, 7, 23), [(repo, details, brief)])
        self.assertIn("<!doctype html>", html)
        self.assertIn("https://github.com/octocat/hello-world", html)
        self.assertIn("GitHub Trending ACG 日报", html)
        self.assertIn("约 3 分钟读完", html)

    def test_renders_an_empty_filtered_edition(self) -> None:
        report = render_markdown(date(2026, 7, 23), [])
        html = render_email_html(date(2026, 7, 23), [])

        self.assertIn("今天不硬凑", report)
        self.assertIn("没有项目达到 ACG", report)
        self.assertIn("今天不硬凑", html)
        self.assertIn("<!doctype html>", html)

    def test_featured_section_prefers_category_diversity(self) -> None:
        details = RepositoryDetails()
        agent_brief = ProjectBrief(
            summary="Agent 项目",
            problem="",
            highlights=["Agent 亮点"],
            target_users=[],
            why_trending="",
            caveat="注意",
            category="AI Agent / Skills",
        )
        game_brief = ProjectBrief(
            summary="游戏项目",
            problem="",
            highlights=["游戏亮点"],
            target_users=[],
            why_trending="",
            caveat="注意",
            category="游戏开发",
        )
        items = [
            (
                TrendingRepository(
                    rank=index,
                    full_name=f"agent/project-{index}",
                    url=f"https://github.com/agent/project-{index}",
                    stars_today=400 - index,
                ),
                details,
                agent_brief,
            )
            for index in range(1, 4)
        ]
        items.append(
            (
                TrendingRepository(
                    rank=4,
                    full_name="studio/game",
                    url="https://github.com/studio/game",
                    stars_today=50,
                ),
                details,
                game_brief,
            )
        )

        report = render_markdown(date(2026, 7, 23), items)

        self.assertIn("### 2. [studio/game]", report)
        self.assertIn("· 游戏开发", report)
        self.assertIn("今日 +50", report)

    def test_renders_radar_source_without_fake_daily_stars(self) -> None:
        repo = TrendingRepository(
            rank=1,
            full_name="creator/video-tool",
            url="https://github.com/creator/video-tool",
            description="Video editing tool",
            language="Python",
            total_stars=1_234,
            source="radar",
            history_label="本周首次收录",
        )
        details = RepositoryDetails()
        brief = ProjectBrief(
            summary="面向创作者的视频剪辑工具",
            problem="",
            highlights=["支持自动剪辑"],
            target_users=[],
            why_trending="",
            caveat="仍需验证",
            category="视频剪辑",
        )

        report = render_markdown(date(2026, 7, 23), [(repo, details, brief)])
        html = render_email_html(date(2026, 7, 23), [(repo, details, brief)])

        self.assertIn("ACG 新发现 1 个", report)
        self.assertIn("★ 1,234", report)
        self.assertNotIn("今日 +0", report)
        self.assertIn("ACG 新发现 1", html)
        self.assertIn("★ 1,234", html)
        self.assertNotIn("今日 +0", html)

    def test_featured_uses_relevance_and_keeps_repeats_in_briefs(self) -> None:
        details = RepositoryDetails()
        items = []
        matches = {}
        for rank, (name, score, label, stars) in enumerate(
            [
                ("studio/repeat", 100, "连续上榜", 200_000),
                ("studio/popular", 65, "本周首次收录", 80_000),
                ("studio/relevant", 92, "本周首次收录", 50),
            ],
            start=1,
        ):
            repo = TrendingRepository(
                rank, name, f"https://github.com/{name}",
                total_stars=stars, source="radar", history_label=label,
            )
            brief = fallback_brief(repo, details)
            items.append((repo, details, brief))
            matches[name] = InterestMatch(name, score, brief.category, "")

        report_date = date(2026, 12, 7)
        report = render_markdown(report_date, items, matches=matches)
        self.assertIn("### 1. [studio/relevant]", report)
        self.assertIn("## 今天只看这 2 个", report)
        self.assertIn("## 更多 ACG 新发现\n\n- **[studio/repeat]", report)
        self.assertNotIn("今天只看这", render_email_html(report_date, items[:1], matches=matches))


if __name__ == "__main__":
    unittest.main()
