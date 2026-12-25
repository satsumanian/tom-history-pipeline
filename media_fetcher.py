"""Wikimedia Commons / Wikipedia から実在する現地写真・歴史資料を自動検索し、
解像度・ライセンス・視覚品質（Gemini Vision 選別）で厳選取得するモジュール。
"""

import io
import json
import os
import re
from pathlib import Path
from typing import Any

import requests
from PIL import Image
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from channels import ChannelConfig, get_channel

load_dotenv()

ROOT = Path(__file__).parent
USER_AGENT = "AtlasCastDocumentaryPipeline/3.0 (educational documentary project)"

# 映像素材として不向きなファイル名パターン（旗・紋章・アイコン・SVG系など）
EXCLUDE_NAME_PATTERNS = re.compile(
    r"(flag_of|coat_of_arms|emblem|logo|icon|symbol|commons-logo|wiki|ambox|padlock|question_book|blank_map|stub|disambig|red_pog|blue_pog|location_dot)",
    re.IGNORECASE,
)


class MediaPick(BaseModel):
    """Gemini Vision による画像選定結果の1件"""

    candidate_index: int
    visual_description: str
    suggested_caption: str
    quality_score: int


class MediaSelectionResult(BaseModel):
    """Gemini Vision による選定画像リスト"""

    picks: list[MediaPick]


def _clean_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    return re.sub(r"\s+", " ", txt).strip()


def _fetch_commons_image_info(file_titles: list[str]) -> list[dict[str, Any]]:
    """Wikimedia Commons のファイルタイトル群から画像URL・解像度・ライセンス情報を取得する"""
    if not file_titles:
        return []

    url = "https://commons.wikimedia.org/w/api.php"
    results: list[dict[str, Any]] = []
    headers = {"User-Agent": USER_AGENT}

    for i in range(0, len(file_titles), 20):
        chunk = file_titles[i : i + 20]
        params = {
            "action": "query",
            "titles": "|".join(chunk),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1280,
            "format": "json",
        }
        try:
            res = requests.get(url, params=params, headers=headers, timeout=15)
            res.raise_for_status()
            pages = res.json().get("query", {}).get("pages", {})
            for p in pages.values():
                title = p.get("title", "")
                if EXCLUDE_NAME_PATTERNS.search(title):
                    continue
                infos = p.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                mime = info.get("mime", "")
                if mime not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                w = int(info.get("width", 0))
                h = int(info.get("height", 0))
                if w < 600 or h < 380:
                    continue
                aspect = w / max(1, h)
                if aspect > 2.8 or aspect < 0.38:
                    continue

                ext = info.get("extmetadata") or {}
                license_name = _clean_html((ext.get("LicenseShortName") or {}).get("value", ""))
                artist = _clean_html((ext.get("Artist") or {}).get("value", ""))
                desc = _clean_html((ext.get("ImageDescription") or {}).get("value", ""))
                thumb_url = info.get("thumburl") or info.get("url")
                results.append(
                    {
                        "title": title,
                        "url": thumb_url,
                        "orig_url": info.get("url", thumb_url),
                        "description_url": info.get("descriptionurl", ""),
                        "width": w,
                        "height": h,
                        "mime": mime,
                        "license": license_name or "Wikimedia Commons",
                        "artist": artist[:80],
                        "raw_desc": desc[:240],
                    }
                )
        except Exception as e:
            print(f"  [Media] Commons metadata fetch warning: {e}", flush=True)

    return results


def _search_wikipedia_images(wiki_titles: list[str]) -> list[str]:
    """Wikipedia 記事内で実際に使用されている画像ファイルタイトルを取得する"""
    url = "https://en.wikipedia.org/w/api.php"
    headers = {"User-Agent": USER_AGENT}
    collected_files: list[str] = []

    for title in wiki_titles:
        try:
            params = {
                "action": "query",
                "titles": title,
                "prop": "pageimages|images",
                "piprop": "name",
                "imlimit": 12,
                "format": "json",
                "redirects": 1,
            }
            res = requests.get(url, params=params, headers=headers, timeout=12)
            res.raise_for_status()
            pages = res.json().get("query", {}).get("pages", {})
            for p in pages.values():
                if p.get("pageimage"):
                    collected_files.append(f"File:{p['pageimage']}")
                for im in p.get("images", []):
                    im_t = im.get("title", "")
                    if any(im_t.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                        collected_files.append(im_t)
        except Exception:
            pass

    return collected_files


def _search_commons_queries(queries: list[str], limit_per_query: int = 5) -> list[str]:
    """Wikimedia Commons からキーワード検索で画像ファイルタイトルを取得する"""
    url = "https://commons.wikimedia.org/w/api.php"
    headers = {"User-Agent": USER_AGENT}
    titles: list[str] = []

    for q in queries:
        try:
            params = {
                "action": "query",
                "list": "search",
                "srsearch": f"{q} filetype:bitmap",
                "srnamespace": 6,
                "srlimit": limit_per_query,
                "format": "json",
            }
            res = requests.get(url, params=params, headers=headers, timeout=12)
            res.raise_for_status()
            for item in res.json().get("query", {}).get("search", []):
                t = item.get("title", "")
                if any(t.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                    titles.append(t)
        except Exception:
            pass

    return titles


def _download_image_bytes(url: str) -> bytes | None:
    try:
        res = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        res.raise_for_status()
        return res.content
    except Exception:
        return None


def _select_with_gemini_vision(
    topic: dict[str, Any],
    candidates: list[dict[str, Any]],
    max_picks: int = 5,
    channel: ChannelConfig | None = None,
) -> list[dict[str, Any]]:
    """ダウンロード済み候補画像を Gemini Vision に一括提示し、映像映えする写真を選別する"""
    ch = channel or get_channel()
    api_key = ch.get_shared_env("GEMINI_API_KEY")
    if not api_key or not candidates:
        return candidates[:max_picks]

    client = genai.Client(api_key=api_key)
    hook_text = topic.get("hook_paradox") or topic.get("hook_angle", "")
    if ch.channel_id == "money_loopholes":
        prefer_hint = (
            "PREFER: real storefront/product/aircraft/headquarters photos, real courtroom/financial buildings, "
            "historic stock exchange or news archive photos that immediately tell the story at 0.0 seconds."
        )
    elif ch.channel_id == "extreme_science":
        prefer_hint = (
            "PREFER: dramatic NASA/spacecraft/bridge/skyscraper/cockpit/ocean/engineering structure photos "
            "and real archival incident documentation that immediately grab visual attention."
        )
    else:
        prefer_hint = (
            "PREFER: dramatic real landscape photographs, satellite views, historical photos, borders/signs/monuments "
            "that grab viewer attention on frame 1."
        )

    parts: list[Any] = [
        (
            f"You are selecting real documentary archival photographs for a viral YouTube Short ({ch.niche_label}).\n"
            f"TOPIC: {topic['id']} ({topic['region_label']})\n"
            f"HOOK: {hook_text}\n\n"
            f"Select the TOP {max_picks} visually compelling, sharp, authentic images from the numbered candidates below.\n"
            f"{prefer_hint}\n"
            "RANK #1 MUST be the strongest, highest-contrast real photo suitable for a 0.0-second scroll-stopping opener.\n"
            "REJECT: blurry portraits, generic white-background text slides, walls of illegible text, unrelated clipart.\n"
            "For each pick, write a concrete 1-sentence `visual_description` describing what is ACTUALLY visible in the photo, "
            "and a punchy 2-5 word uppercase `suggested_caption`."
        )
    ]

    valid_indices: list[int] = []
    for idx, c in enumerate(candidates):
        raw = c.get("_bytes")
        if not raw:
            continue
        try:
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            img.thumbnail((640, 640))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82)
            parts.append(f"\nCandidate #{idx}: {c['title']} | Desc: {c['raw_desc'][:120]}")
            parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))
            valid_indices.append(idx)
        except Exception:
            continue

    if not valid_indices:
        return candidates[:max_picks]

    review_pref = os.environ.get("GEMINI_REVIEW_MODEL", "gemini-3.8-flash").strip()
    vision_chain: list[str] = []
    for _m in (review_pref, "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
        if _m and _m not in vision_chain:
            vision_chain.append(_m)

    for model_name in vision_chain:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MediaSelectionResult,
                    temperature=0.2,
                ),
            )
            parsed = MediaSelectionResult.model_validate_json(resp.text)
            chosen: list[dict[str, Any]] = []
            seen_idx: set[int] = set()
            for pick in sorted(parsed.picks, key=lambda x: x.quality_score, reverse=True):
                ci = pick.candidate_index
                if ci in valid_indices and ci not in seen_idx:
                    seen_idx.add(ci)
                    item = dict(candidates[ci])
                    item["visual_description"] = pick.visual_description
                    item["suggested_caption"] = pick.suggested_caption
                    item["quality_score"] = pick.quality_score
                    chosen.append(item)
                if len(chosen) >= max_picks:
                    break
            if chosen:
                return chosen
        except Exception as e:
            print(f"  [Media Vision] {model_name} skipped ({str(e)[:100]})", flush=True)

    return candidates[:max_picks]


def prepare_topic_media(
    topic: dict[str, Any],
    force_refresh: bool = False,
    channel: str | ChannelConfig | None = None,
) -> list[dict[str, Any]]:
    """トピック用の検証済み実在画像をダウンロード＆キャッシュし、マニフェストを返す"""
    ch = channel if isinstance(channel, ChannelConfig) else get_channel(channel)
    media_root = ch.output_dir / "media"
    ep_id = topic["id"]
    ep_dir = media_root / ep_id
    manifest_path = ep_dir / "media_manifest.json"

    if manifest_path.exists() and not force_refresh:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest and all((ep_dir / m["filename"]).exists() for m in manifest):
                print(f"  [Media] Cached media loaded ({len(manifest)} images) -> {ep_dir}", flush=True)
                return manifest
        except Exception:
            pass

    ep_dir.mkdir(parents=True, exist_ok=True)
    print(f"  [Media/{ch.channel_id}] Searching Wikimedia & Wikipedia for `{ep_id}`...", flush=True)

    wiki_files = _search_wikipedia_images(topic.get("wiki_titles", []))
    raw_queries = list(topic.get("media_queries") or []) + list(topic.get("image_queries") or [])
    dedup_queries = list(dict.fromkeys(q.strip() for q in raw_queries if q and q.strip()))
    commons_files = _search_commons_queries(dedup_queries, limit_per_query=4)

    # 重複排除しつつ Wikipedia 代表写真を優先配置
    seen_titles: set[str] = set()
    ordered_titles: list[str] = []
    for t in wiki_files + commons_files:
        norm = t.strip()
        if norm and norm not in seen_titles:
            seen_titles.add(norm)
            ordered_titles.append(norm)

    infos = _fetch_commons_image_info(ordered_titles[:24])
    if not infos:
        print("  [Media Warning] 条件を満たす Wikimedia 画像が見つかりませんでした。", flush=True)
        manifest_path.write_text("[]", encoding="utf-8")
        return []

    # 上位11枚をメモリダウンロードして Gemini Vision で品質選定（5枚厳選）
    candidates: list[dict[str, Any]] = []
    for item in infos[:11]:
        raw = _download_image_bytes(item["url"])
        if raw and len(raw) > 8000:
            item["_bytes"] = raw
            candidates.append(item)

    selected = _select_with_gemini_vision(topic, candidates, max_picks=5, channel=ch)

    manifest: list[dict[str, Any]] = []
    for idx, item in enumerate(selected, 1):
        raw = item.get("_bytes")
        if not raw:
            continue
        try:
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            img.thumbnail((1280, 1280))
            fname = f"media_{idx:02d}.jpg"
            img.save(ep_dir / fname, format="JPEG", quality=90)
            w, h = img.size
            manifest.append(
                {
                    "media_id": f"media_{idx:02d}",
                    "filename": fname,
                    "width": w,
                    "height": h,
                    "title": item["title"],
                    "visual_description": item.get("visual_description") or item.get("raw_desc") or item["title"],
                    "suggested_caption": item.get("suggested_caption") or topic["region_label"],
                    "license": item.get("license", "Wikimedia Commons"),
                    "artist": item.get("artist", ""),
                    "source_url": item.get("description_url", item["orig_url"]),
                }
            )
            print(
                f"    + {fname} ({w}x{h}) [{item.get('license', 'CC')}] : {manifest[-1]['visual_description'][:70]}",
                flush=True,
            )
        except Exception as e:
            print(f"    ! Image save error: {e}", flush=True)

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", type=str, default=None)
    ns = ap.parse_args()
    ch_cfg = get_channel(ns.channel)
    topics = json.loads(ch_cfg.topics_path.read_text(encoding="utf-8"))
    prepare_topic_media(topics[0], force_refresh=True, channel=ch_cfg)
