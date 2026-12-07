from __future__ import annotations

import re
from collections import Counter
from datetime import date
from html import escape

from .models import InterestMatch, ProjectBrief, RepositoryDetails, TrendingRepository


FEATURED_COUNT = 3
REPO_LINK_STYLE = (
    "color:#173b67;text-decoration:underline;word-wrap:break-word;overflow-wrap:anywhere;"
)
ACCESS_RESTRICTION = re.compile(
    r"禁止|不得|仅供(?:个人|学习|展示|非商业)|非商用|非商业(?:使用|用途)|"
    r"(?:许可|授权).{0,8}(?:限制|待确认)|"
    r"(?<![无不未])(?:需要?|必须)\s*(?:购买|订阅|付费|开通|Pro\b|Plus\b|Premium\b)",
    re.IGNORECASE,
)


def _compact(text: str, limit: int) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[: limit - 1].rstrip()}…"


def _compact_fragment(text: str, limit: int) -> str:
    return _compact(text.rstrip("。；;，, "), limit)


def _featured_copy(brief: ProjectBrief) -> tuple[str, str]:
    summary = _compact(brief.summary, 65)
    primary = next((item for item in brief.highlights if item.strip()), "")
    if not primary or primary.startswith("可以用来试用或扩展："):
        return summary, ""

    def normalized(text: str) -> str:
        text = re.sub(r"^(?:可以用来|可以|可用于|可用来)", "", text.strip())
        return re.sub(r"[\W_]+", "", text).casefold()

    headline = _compact_fragment(primary, 80)
    use_key = normalized(primary)
    summary_key = normalized(brief.summary)
    if summary_key and summary_key in use_key:
        summary = ""
    return headline, summary


def _category_badge(category: str) -> str:
    return (
        '<span style="display:inline-block;background:#e8f1fc;color:#194573;'
        'border-radius:5px;padding:2px 7px;font-size:12px;line-height:1.5;'
        f'font-weight:600;">{escape(category)}</span>'
    )


def _email_caveat(caveat: str) -> str:
    if not caveat.strip():
        return ""

    emphasized = ACCESS_RESTRICTION.search(caveat)
    style = (
        "background:#fff4dc;color:#703b12;border-radius:6px;padding:8px 10px;"
        if emphasized
        else "border-top:1px solid #e5eaf0;color:#4b5563;padding-top:10px;"
    )
    label = "试用限制" if emphasized else "提醒"
    return (
        f'<p style="{style}font-size:14px;line-height:1.55;margin:12px 0 0;">'
        f'<strong>{label}：</strong>{escape(_compact(caveat, 75))}</p>'
    )


def _source_label(repo: TrendingRepository) -> str:
    return "ACG 新发现" if repo.source == "radar" else "GitHub Trending"


def _popularity_label(repo: TrendingRepository) -> str:
    if repo.source == "radar":
        return f"★ {repo.total_stars:,}"
    return f"今日 +{repo.stars_today:,}"


def _split_items(
    items: list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
    matches: dict[str, InterestMatch] | None = None,
) -> tuple[
    list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
    list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
]:
    matches = matches or {}

    def priority(item: tuple[TrendingRepository, RepositoryDetails, ProjectBrief]):
        repo = item[0]
        match = matches.get(repo.full_name)
        return (
            match.score if match else 0,
            match.ranking_score if match else 0.0,
            repo.star_gain,
            repo.stars_today,
        )

    ranked = sorted(
        (item for item in items if item[0].history_label == "本周首次收录"),
        key=priority,
        reverse=True,
    )

    featured: list[
        tuple[TrendingRepository, RepositoryDetails, ProjectBrief]
    ] = []
    featured_categories: set[str] = set()
    for item in ranked:
        category = item[2].category
        if category not in featured_categories:
            featured.append(item)
            featured_categories.add(category)
        if len(featured) == FEATURED_COUNT:
            break

    featured_names = {repo.full_name for repo, _, _ in featured}
    for item in ranked:
        if len(featured) == FEATURED_COUNT:
            break
        if item[0].full_name not in featured_names:
            featured.append(item)
            featured_names.add(item[0].full_name)

    remaining = [
        item
        for item in items
        if item[0].full_name not in featured_names
    ]
    return featured, remaining


def _hottest_project(
    items: list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
) -> TrendingRepository:
    return max(
        (repo for repo, _, _ in items),
        key=lambda repo: (repo.stars_today, repo.star_gain, repo.total_stars),
    )


def render_markdown(
    report_date: date,
    items: list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
    *,
    matches: dict[str, InterestMatch] | None = None,
) -> str:
    if not items:
        return "\n".join(
            [
                f"# GitHub Trending ACG 日报 · {report_date.isoformat()}",
                "",
                "> 今日没有项目达到 ACG / 创作者工具相关性标准",
                "",
                "## 今天不硬凑",
                "",
                "今天的 Trending 与 ACG 雷达中，没有发现足够相关的 AI Agent、",
                "游戏、动画、视频、绘画、3D、语音或其他 ACG 创作项目。",
                "",
                "宁可少发，也不拿通用框架、数据库、金融或炒币项目凑数。",
                "",
                "---",
                "",
                "项目来自 GitHub Trending 与 GitHub Search；相关性由 AI 筛选。",
                "",
            ]
        )

    categories = Counter(brief.category for _, _, brief in items)
    dominant_category, dominant_count = categories.most_common(1)[0]
    featured, remaining = _split_items(items, matches)
    hottest = _hottest_project(items)
    trending_count = sum(repo.source != "radar" for repo, _, _ in items)
    radar_count = len(items) - trending_count

    lines = [
        f"# GitHub Trending ACG 日报 · {report_date.isoformat()}",
        "",
        f"> 约 3 分钟读完 · Trending 精选 {trending_count} 个 · "
        f"ACG 新发现 {radar_count} 个",
        "",
        "## 今天先知道",
        "",
        f"- **主线：** {dominant_category} 项目最多，占 {dominant_count}/{len(items)}",
        f"- **最热：** [{hottest.full_name}]({hottest.url})，"
        f"{_popularity_label(hottest)}",
        "",
    ]
    if featured:
        lines.extend([f"## 今天只看这 {len(featured)} 个", ""])

    for index, (repo, _, brief) in enumerate(featured, start=1):
        highlight = _compact_fragment(brief.highlights[0], 55)
        lines.extend(
            [
                f"### {index}. [{repo.full_name}]({repo.url}) · {brief.category}",
                "",
                f"> {_source_label(repo)} · {repo.history_label} · "
                f"{_popularity_label(repo)}",
                "",
                _compact(brief.summary, 65),
                "",
                f"- **能做什么：** {highlight}",
                f"- **提醒：** {_compact(brief.caveat, 60)}",
                "",
            ]
        )

    for source, title in (
        ("trending", "更多 GitHub Trending 精选"),
        ("radar", "更多 ACG 新发现"),
    ):
        source_items = [
            item
            for item in remaining
            if (item[0].source == "radar") == (source == "radar")
        ]
        if source_items:
            lines.extend([f"## {title}", ""])
        for repo, _, brief in source_items:
            language = repo.language or "未标注语言"
            lines.append(
                f"- **[{repo.full_name}]({repo.url})** · {brief.category} — "
                f"{_compact(brief.summary, 70)} "
                f"`{repo.history_label} · {language} · {_popularity_label(repo)}`"
            )
        if source_items:
            lines.append("")

    lines.extend(
        [
            "---",
            "",
            "项目来自 GitHub Trending 与 GitHub Search；相关性和简介由 AI 整理。",
            "",
        ]
    )
    return "\n".join(lines)


def render_email_html(
    report_date: date,
    items: list[tuple[TrendingRepository, RepositoryDetails, ProjectBrief]],
    *,
    matches: dict[str, InterestMatch] | None = None,
) -> str:
    if not items:
        return f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>GitHub Trending ACG 日报 · {report_date.isoformat()}</title>
  </head>
  <body style="margin:0;background:#f4f6f8;font-family:-apple-system,BlinkMacSystemFont,
               'Segoe UI','PingFang SC','Microsoft YaHei',Arial,sans-serif;color:#111827;">
    <main style="max-width:680px;margin:0 auto;padding:24px 14px 40px;">
      <header style="background:#111827;color:#ffffff;border-radius:16px;padding:24px 22px;">
        <div style="color:#93c5fd;font-size:13px;letter-spacing:.08em;">ACG OPEN SOURCE DAILY</div>
        <h1 style="font-size:25px;line-height:1.3;margin:7px 0 4px;">
          GitHub Trending ACG 日报
        </h1>
        <div style="color:#d1d5db;">{report_date.isoformat()}</div>
      </header>
      <section style="background:#ffffff;border:1px solid #e5e7eb;border-radius:14px;
                      padding:20px;margin:16px 0;">
        <h2 style="font-size:18px;margin:0 0 10px;">今天不硬凑</h2>
        <p style="color:#4b5563;font-size:15px;line-height:1.7;margin:0;">
          今天没有项目达到 ACG / 创作者工具相关性标准。宁可少发，
          也不拿通用框架、数据库、金融或炒币项目凑数。
        </p>
      </section>
    </main>
  </body>
</html>
"""

    categories = Counter(brief.category for _, _, brief in items)
    dominant_category, dominant_count = categories.most_common(1)[0]
    featured, remaining = _split_items(items, matches)
    hottest = _hottest_project(items)
    featured_heading = (
        f'<h2 style="font-size:18px;margin:24px 0 12px;">今天只看这 {len(featured)} 个</h2>'
        if featured else ""
    )
    trending_count = sum(repo.source != "radar" for repo, _, _ in items)
    radar_count = len(items) - trending_count

    cards: list[str] = []
    for repo, _, brief in featured:
        headline, summary = _featured_copy(brief)
        supporting_copy = (
            '<p style="color:#4b5563;font-size:14px;line-height:1.55;margin:6px 0 0;">'
            f'{escape(summary)}</p>'
            if summary else ""
        )

        cards.append(
            f"""
            <section style="background:#ffffff;border:1px solid #dce5ef;border-radius:14px;
                            padding:20px;margin:0 0 12px;">
              <h3 style="font-size:20px;line-height:1.35;margin:0 0 8px;">
                <a href="{escape(repo.url, quote=True)}"
                   style="{REPO_LINK_STYLE}">{escape(repo.full_name)}</a>
              </h3>
              <p style="color:#14263a;font-size:16px;line-height:1.6;
                        font-weight:600;margin:0;">
                {escape(headline)}
              </p>
              {supporting_copy}
              <div style="color:#4b5563;font-size:13px;line-height:1.65;margin:10px 0 0;">
                {_category_badge(brief.category)}
                <span style="display:inline-block;margin-left:6px;color:#374151;">
                  {escape(_popularity_label(repo))} Star
                </span>
                <span style="display:inline-block;margin-left:6px;">
                  {escape(_source_label(repo))} · {escape(repo.history_label)}
                </span>
              </div>
              {_email_caveat(brief.caveat)}
            </section>
            """
        )

    def quick_section(
        source_items: list[
            tuple[TrendingRepository, RepositoryDetails, ProjectBrief]
        ],
        title: str,
    ) -> str:
        if not source_items:
            return ""
        quick_items = []
        for index, (repo, _, brief) in enumerate(source_items):
            divider = "border-top:1px solid #e5eaf0;" if index else ""
            quick_items.append(
                f"""
        <div style="padding:10px 0;{divider}">
          <div style="font-size:15px;line-height:1.5;">
            <a href="{escape(repo.url, quote=True)}"
               style="{REPO_LINK_STYLE}font-weight:700;">{escape(repo.full_name)}</a>
            {_category_badge(brief.category)}
          </div>
          <p style="color:#4b5563;font-size:14px;line-height:1.55;margin:3px 0 0;">
            {escape(_compact(brief.summary, 70))}
            <span style="display:inline-block;color:#374151;">· {escape(_popularity_label(repo))} Star</span>
          </p>
        </div>
        """
            )
        return f"""
        <section style="background:#ffffff;border:1px solid #e5e7eb;border-radius:14px;
                        padding:14px 18px 8px;margin:20px 0;">
          <h2 style="font-size:18px;margin:0 0 4px;">{escape(title)}</h2>
          {"".join(quick_items)}
        </section>
        """

    remaining_trending = [
        item for item in remaining if item[0].source != "radar"
    ]
    remaining_radar = [
        item for item in remaining if item[0].source == "radar"
    ]
    quick_sections = (
        quick_section(remaining_trending, "更多 GitHub Trending 精选")
        + quick_section(remaining_radar, "更多 ACG 新发现")
    )

    return f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>GitHub Trending ACG 日报 · {report_date.isoformat()}</title>
  </head>
  <body style="margin:0;background:#f4f6f8;font-family:-apple-system,BlinkMacSystemFont,
               'Segoe UI','PingFang SC','Microsoft YaHei',Arial,sans-serif;color:#111827;">
    <main style="max-width:680px;margin:0 auto;padding:24px 14px 40px;">
      <header style="background:#122640;color:#ffffff;border-radius:16px;padding:24px 22px;">
        <div style="color:#93c5fd;font-size:13px;letter-spacing:.08em;">ACG OPEN SOURCE DAILY</div>
        <h1 style="font-size:25px;line-height:1.3;margin:7px 0 4px;">
          GitHub Trending ACG 日报
        </h1>
        <div style="color:#d1d5db;">
          {report_date.isoformat()} · 约 3 分钟读完 · Trending {trending_count}
          · ACG 新发现 {radar_count}
        </div>
      </header>
      <section style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:14px;
                      padding:15px 18px;margin:16px 0;">
        <p style="margin:0 0 6px;line-height:1.55;">
          <strong>今日主线：</strong>{escape(dominant_category)} 项目最多，
          占 {dominant_count}/{len(items)}
        </p>
        <p style="margin:0;line-height:1.55;">
          <strong>最热项目：</strong>
          <a href="{escape(hottest.url, quote=True)}" style="{REPO_LINK_STYLE}">
            {escape(hottest.full_name)}
          </a>
          · {escape(_popularity_label(hottest))}
        </p>
      </section>
      {featured_heading}
      {"".join(cards)}
      {quick_sections}
      <footer style="color:#6b7280;font-size:12px;line-height:1.6;text-align:center;
                     padding:18px 10px;">
        项目来自 GitHub Trending 与 GitHub Search；相关性和简介由 AI 整理。
      </footer>
    </main>
  </body>
</html>
"""
