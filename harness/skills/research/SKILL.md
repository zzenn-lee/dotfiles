---
name: research
description: Use when the user asks to research something for the project and keep the findings — papers, market or competitor research, assets (art/sound/fonts) with licenses, tools or API docs — e.g. "/research 2D 로그라이트 시장", "자료 조사해 줘", "에셋 찾아 줘", "논문 찾아봐". Records results in ref/ as source cards and a topic note.
argument-hint: "<질문>"
---

# research

Plan → parallel research → one card per source in `ref/<type>/<id>.md` → one topic note answering
the question → `ref/INDEX.md`. Search method follows Claude's deep-research: split the question,
research the parts in parallel, search short and read pages in full, never invent.
Uses only WebSearch and WebFetch (no other skills).

## 1. Clarify only if it changes the research

Ask (once) only about ambiguous terms, region, platform or target that would change where to look.

## 2. Plan and confirm

Show and ask "이대로 할까요?":
- 종류: paper | market | asset | doc | tutorial | discussion (one or more)
- 하위 질문: 1–5, mutually exclusive. 1 for a single fact, 3 by default, 5 for many entities or
  regions. "빠르게" → 1.
- 볼 곳 per sub-question (e.g. papers: arXiv, Semantic Scholar, ACL Anthology; market: Steam,
  SteamDB, publisher pages; assets: Kenney, OpenGameArt, itch.io; docs: official docs first).
- 예상 검색 수: sub-questions × about 10.
- 연결: requirement IDs from docs/specs, or `change:<이름>` for an open change.

## 3. Research (parallel)

Spawn one general-purpose subagent per sub-question, all in one message. Give each: the
sub-question, key questions, sources to prefer, constraints, the existing `ref/INDEX.md` rows (to
avoid duplicates), and this method:

- Loop: note the gap → search with short queries (≤ 5 words) → open promising pages with WebFetch
  (snippets mislead) → repeat. Never repeat a query; vary it. Stop when answered, when nothing new
  appears, or at 15 tool calls.
- Prefer primary sources (official site, the paper, the license page). Mark speculation as such.
  When sources disagree, record both. When nothing reliable exists, say so.
- Write one card per source (format below) to `ref/<type>/<id>.md`. If a card with the same
  normalized URL (no trailing slash, no tracking params), DOI or arXiv id exists, update its
  `accessed` date and body instead.
- Return: card ids written, 3–5 cited findings for its sub-question, gaps.

## 4. Topic note

If two or more cards answer the question, write `ref/topics/<주제>.md` yourself from the
subagents' returns and the cards:

```markdown
# <주제>
질문: <질문> · 조사: YYYY-MM-DD · 연결: R-012
## 결론
<1–3 lines>
## 비교            (when comparing options: one row per card id)
## 추론            (bullets, each citing card ids)
## 못 찾은 것
```

## 5. Index and reply

Add one row per new card to `ref/INDEX.md`: `| id | 종류 | 제목 | 신뢰도 | 태그 |`. Reply with the
conclusion (3–5 lines), the number of new/updated cards, and what was not found.

## Card format

```markdown
---
id: <authoryear | short-name>        # keshav2007, comp-vampire-survivors, kenney-tiny-dungeon
type: paper | market | asset | doc | tutorial | discussion
title: <제목>
url: <링크>
accessed: YYYY-MM-DD
tier: C                               # A 원본·공식 · B 믿을 만한 2차 · C 커뮤니티·추정·AI 조사
license: <라이선스>                    # required for assets
used_by: [R-012]                      # or [change:<이름>]
tags: [..]
# paper:  authors, year, venue, doi
# market: metrics (one line each: "값 (YYYY-MM-DD, 출처)", estimates marked 추정), features
# asset:  author, license_url, attribution ("<title> by <author> (<source>), <license>"),
#         files (only once downloaded into this project: its path, e.g. assets/art/tiny-dungeon/)
---
- <요점>
- 왜: <이 프로젝트에 왜 필요한지, R-ID>
- 주의: <한계, 확인할 것>
```

Rules: ≤ 40 lines per card, ≤ 5 body bullets. Paraphrase; a quote is ≤ 2 sentences with its
location. Never copy full articles or paywalled PDFs. Every number gets a date and a source. New
cards start at `tier: C`; only the user raises a tier after checking the original
(`tier: A` + `verified: YYYY-MM-DD`).
