#!/usr/bin/env node
// Naver Blog MCP server — search blogs, read full posts, list a blogger's recent posts.
// No API key needed (scrapes public pages). If NAVER API HUB keys (NCP_APIGW_*) or NAVER_CLIENT_ID/SECRET are set,
// search_blogs can use the official Search API via source="api".
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import * as cheerio from "cheerio";

const DESKTOP_UA =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36";
const MOBILE_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";

async function get(url, ua = DESKTOP_UA) {
  const res = await fetch(url, {
    headers: { "User-Agent": ua, "Accept-Language": "ko-KR,ko;q=0.9" },
  });
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
  return res.text();
}

const POST_RE = /^https?:\/\/(?:m\.)?blog\.naver\.com\/([A-Za-z0-9_-]+)\/(\d+)/;

function parsePostUrl(input) {
  const s = input.trim();
  let m = s.match(POST_RE);
  if (m) return { blogId: m[1], logNo: m[2] };
  try {
    const u = new URL(s);
    const blogId = u.searchParams.get("blogId");
    const logNo = u.searchParams.get("logNo");
    if (blogId && logNo) return { blogId, logNo };
  } catch {}
  throw new Error(`Unrecognized Naver blog post URL: ${input}`);
}

const clean = (t) => t.replace(/[​﻿]/g, "").replace(/[ \t]+/g, " ").trim();

// ---------- search (scrape) ----------
const SORT = { relevance: "so:r", latest: "so:dd" };
const PERIOD = { all: "all", "1d": "1d", "1w": "1w", "1m": "1m", "3m": "3m", "6m": "6m", "1y": "1y" };

async function searchScrape({ query, sort, period, page }) {
  const params = new URLSearchParams({
    ssc: "tab.blog.all",
    query,
    sm: "tab_opt",
    nso: `${SORT[sort]},p:${PERIOD[period]}`,
    start: String((page - 1) * 30 + 1),
  });
  const html = await get(`https://search.naver.com/search.naver?${params}`);
  const $ = cheerio.load(html);
  const byUrl = new Map();
  let lastBlog = null;
  $("a[href], span.sds-comps-profile-info-subtext").each((_, el) => {
    const $el = $(el);
    if (el.tagName === "span") {
      if (lastBlog && !lastBlog.date) lastBlog.date = clean($el.text());
      return;
    }
    const href = $el.attr("href");
    const home = href.match(/^https:\/\/blog\.naver\.com\/([A-Za-z0-9_-]+)\/?$/);
    if (home && $el.closest(".sds-comps-profile-info-title").length) {
      lastBlog = { blogName: clean($el.find("span").first().text()), blogId: home[1], date: null };
      return;
    }
    const m = href.match(POST_RE);
    if (!m) return;
    const url = `https://blog.naver.com/${m[1]}/${m[2]}`;
    if (!byUrl.has(url)) {
      byUrl.set(url, {
        url,
        title: "",
        snippet: "",
        blogName: lastBlog?.blogId === m[1] ? lastBlog.blogName : "",
        date: lastBlog?.blogId === m[1] ? lastBlog.date : "",
      });
    }
    const item = byUrl.get(url);
    const text = clean($el.children("span").first().text());
    if (!text) return;
    if (!item.title) item.title = text;
    else if (!item.snippet && text !== item.title) item.snippet = text;
  });
  return [...byUrl.values()].filter((r) => r.title);
}

// ---------- search (official API) ----------
async function searchApi({ query, sort, page }) {
  // NAVER API HUB keys (new) first, then the old Developer Center keys (valid until 2027-06-30).
  const hubId = process.env.NCP_APIGW_API_KEY_ID;
  const hubKey = process.env.NCP_APIGW_API_KEY;
  const id = process.env.NAVER_CLIENT_ID;
  const secret = process.env.NAVER_CLIENT_SECRET;
  if (!(hubId && hubKey) && !(id && secret)) {
    throw new Error("NCP_APIGW_API_KEY_ID/KEY 또는 NAVER_CLIENT_ID/SECRET 이 필요해요");
  }
  const params = new URLSearchParams({
    query,
    display: "30",
    start: String((page - 1) * 30 + 1),
    sort: sort === "latest" ? "date" : "sim",
  });
  const res = hubId && hubKey
    ? await fetch(`https://naverapihub.apigw.ntruss.com/search/v1/blog?${params}`, {
        headers: { "X-NCP-APIGW-API-KEY-ID": hubId, "X-NCP-APIGW-API-KEY": hubKey },
      })
    : await fetch(`https://openapi.naver.com/v1/search/blog.json?${params}`, {
        headers: { "X-Naver-Client-Id": id, "X-Naver-Client-Secret": secret },
      });
  if (!res.ok) throw new Error(`Naver API HTTP ${res.status}: ${await res.text()}`);
  const data = await res.json();
  const strip = (s) => cheerio.load(s).text();
  return data.items.map((i) => ({
    url: i.link,
    title: strip(i.title),
    snippet: strip(i.description),
    blogName: i.bloggername,
    date: i.postdate,
  }));
}

// ---------- read post ----------
async function readPost(url, { includeImages }) {
  const { blogId, logNo } = parsePostUrl(url);
  const html = await get(
    `https://m.blog.naver.com/PostView.naver?blogId=${blogId}&logNo=${logNo}`,
    MOBILE_UA
  );
  const $ = cheerio.load(html);
  const title =
    clean($(".se-title-text").first().text()) || $('meta[property="og:title"]').attr("content") || "";
  const blogName = clean($(".blog_author, .nick").first().text()) || $('meta[property="og:site_name"]').attr("content") || "";
  const date = clean($(".blog_date, .se_publishDate").first().text());

  let root = $(".se-main-container").first();
  if (!root.length) root = $("#viewTypeSelector, .post_ct").first(); // older editor
  const lines = [];
  const images = [];
  if (root.length) {
    root.find("script, style").remove();
    root.find(".se-component").length
      ? root.find(".se-component").each((_, comp) => collect($(comp)))
      : collect(root);
  }
  function collect($c) {
    if ($c.hasClass("se-image") || $c.hasClass("se-imageStrip")) {
      $c.find("img").each((_, img) => {
        const src = $(img).attr("data-lazy-src") || $(img).attr("src");
        if (src && !src.startsWith("data:")) images.push(src);
        if (includeImages && src) lines.push(`[이미지] ${src}`);
      });
      const cap = clean($c.find(".se-caption").text());
      if (cap) lines.push(`(캡션) ${cap}`);
      return;
    }
    if ($c.hasClass("se-oglink")) {
      const a = $c.find("a").attr("href");
      const t = clean($c.find(".se-oglink-title").text());
      lines.push(`[링크] ${t} ${a || ""}`.trim());
      return;
    }
    if ($c.hasClass("se-placesMap")) {
      $c.find(".se-map-title, .se-map-address").each((_, e) => lines.push(`[장소] ${clean($(e).text())}`));
      return;
    }
    $c.find("p, li, h1, h2, h3, td, .se-quote").each((_, e) => {
      const t = clean($(e).text());
      if (t) lines.push(t);
    });
    if (!$c.find("p, li, h1, h2, h3, td").length) {
      const t = clean($c.text());
      if (t) lines.push(t);
    }
  }
  const tags = [];
  $(".post_tag a, .tag_area a, .item_tag").each((_, e) => {
    const t = clean($(e).text());
    if (t && !tags.includes(t)) tags.push(t);
  });
  const NOISE = /^(Previous image|Next image|이전 이미지|다음 이미지)$/;
  const text = lines.filter((l, i) => l !== lines[i - 1] && !NOISE.test(l)).join("\n");
  return {
    url: `https://blog.naver.com/${blogId}/${logNo}`,
    title,
    blogName,
    date,
    tags,
    imageCount: images.length,
    text: text || "(본문을 찾지 못했습니다. 비공개 글이거나 구조가 다를 수 있습니다)",
  };
}

// ---------- list blog posts (RSS) ----------
async function listBlogPosts(blogId, limit) {
  const xml = await get(`https://rss.blog.naver.com/${encodeURIComponent(blogId)}.xml`);
  const $ = cheerio.load(xml, { xmlMode: true });
  const blogTitle = $("channel > title").first().text();
  const items = $("item")
    .slice(0, limit)
    .map((_, it) => {
      const $it = $(it);
      return {
        title: $it.find("title").text(),
        url: $it.find("link").text().split("?")[0],
        date: $it.find("pubDate").text(),
        category: $it.find("category").text(),
        tags: $it.find("tag").text(),
        summary: clean(cheerio.load($it.find("description").text()).text()).slice(0, 200),
      };
    })
    .get();
  return { blogId, blogTitle, items };
}

// ---------- MCP ----------
const server = new McpServer({ name: "naver-blog", version: "0.1.0" });
const ok = (obj) => ({ content: [{ type: "text", text: typeof obj === "string" ? obj : JSON.stringify(obj, null, 2) }] });
const fail = (e) => ({ content: [{ type: "text", text: `Error: ${e.message}` }], isError: true });

server.tool(
  "search_blogs",
  "네이버 블로그 검색. 제목/요약/블로그명/날짜/URL 목록을 반환 (페이지당 약 30건). 본문은 read_blog_post로 읽기.",
  {
    query: z.string().describe("검색어"),
    sort: z.enum(["relevance", "latest"]).default("relevance"),
    period: z.enum(["all", "1d", "1w", "1m", "3m", "6m", "1y"]).default("all").describe("기간 필터 (scrape 모드만)"),
    page: z.number().int().min(1).max(30).default(1),
    source: z.enum(["scrape", "api"]).default("scrape").describe("api는 NAVER_CLIENT_ID/SECRET 필요"),
  },
  async (args) => {
    try {
      const results = args.source === "api" ? await searchApi(args) : await searchScrape(args);
      return ok({ query: args.query, page: args.page, count: results.length, results });
    } catch (e) {
      return fail(e);
    }
  }
);

server.tool(
  "read_blog_post",
  "네이버 블로그 글 본문 전체를 텍스트로 읽기. blog.naver.com/{id}/{logNo}, m.blog.naver.com, PostView URL 모두 지원.",
  {
    url: z.string().describe("블로그 글 URL"),
    include_images: z.boolean().default(false).describe("본문 중 이미지 URL도 포함"),
    max_chars: z.number().int().min(500).default(20000),
  },
  async ({ url, include_images, max_chars }) => {
    try {
      const post = await readPost(url, { includeImages: include_images });
      if (post.text.length > max_chars) post.text = post.text.slice(0, max_chars) + "\n…(생략)";
      const { text, ...meta } = post;
      return ok(`${JSON.stringify(meta, null, 2)}\n\n---\n${text}`);
    } catch (e) {
      return fail(e);
    }
  }
);

server.tool(
  "read_blog_posts",
  "여러 블로그 글 본문을 한 번에 읽기 (최대 10개, 병렬).",
  {
    urls: z.array(z.string()).min(1).max(10),
    max_chars_each: z.number().int().min(500).default(6000),
  },
  async ({ urls, max_chars_each }) => {
    const out = await Promise.all(
      urls.map(async (u) => {
        try {
          const p = await readPost(u, { includeImages: false });
          const body = p.text.length > max_chars_each ? p.text.slice(0, max_chars_each) + "\n…(생략)" : p.text;
          return `## ${p.title}\n${p.url} | ${p.blogName} | ${p.date}\n\n${body}`;
        } catch (e) {
          return `## ${u}\nError: ${e.message}`;
        }
      })
    );
    return ok(out.join("\n\n=====\n\n"));
  }
);

server.tool(
  "list_blog_posts",
  "특정 블로거의 최근 글 목록 (RSS, 최대 약 50개).",
  {
    blog_id: z.string().describe("블로그 ID (blog.naver.com/{blog_id})"),
    limit: z.number().int().min(1).max(50).default(20),
  },
  async ({ blog_id, limit }) => {
    try {
      return ok(await listBlogPosts(blog_id, limit));
    } catch (e) {
      return fail(e);
    }
  }
);

await server.connect(new StdioServerTransport());
