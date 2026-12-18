"""Local zero-API card, menu/price-table, poster HTML/PNG, and WeChat inline-CSS renderer.

Supports:
- render-card: Chinese social text cards / posters / covers (HTML + optional Pillow PNG)
- render-table: Menus / price lists / comparison charts / coupons / business cards (HTML + optional Pillow PNG)
- render-wechat: 100% inline-CSS HTML ready to paste into WeChat Official Account editor
- validate-html: Deterministic check for WeChat/H5 HTML safety and completeness
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFont = None

THEMES: dict[str, dict[str, str]] = {
    "china_red": {"bg": "#B91C1C", "card": "#FFFBEB", "accent": "#DC2626", "text": "#1F2937", "muted": "#6B7280", "badge_bg": "#FEF08A", "badge_fg": "#991B1B"},
    "warm_bakery": {"bg": "#FBF6EE", "card": "#FFFFFF", "accent": "#8B4513", "text": "#3B2314", "muted": "#7C5E48", "badge_bg": "#FDE68A", "badge_fg": "#78350F"},
    "fresh_tea": {"bg": "#ECFDF5", "card": "#FFFFFF", "accent": "#047857", "text": "#064E3B", "muted": "#4B7F6E", "badge_bg": "#D1FAE5", "badge_fg": "#065F46"},
    "medical_trust": {"bg": "#F0F9FF", "card": "#FFFFFF", "accent": "#0369A1", "text": "#0C4A6E", "muted": "#475569", "badge_bg": "#E0F2FE", "badge_fg": "#075985"},
    "luxury_gold": {"bg": "#18181B", "card": "#27272A", "accent": "#D97706", "text": "#FAFAFA", "muted": "#D4D4D8", "badge_bg": "#F59E0B", "badge_fg": "#18181B"},
    "tech_navy": {"bg": "#0F172A", "card": "#1E293B", "accent": "#38BDF8", "text": "#F8FAFC", "muted": "#CBD5E1", "badge_bg": "#0284C7", "badge_fg": "#FFFFFF"},
    "vitality_orange": {"bg": "#FFF7ED", "card": "#FFFFFF", "accent": "#EA580C", "text": "#431407", "muted": "#9A3412", "badge_bg": "#FFEDD5", "badge_fg": "#C2410C"},
    "minimal_ink": {"bg": "#F5F5F4", "card": "#FFFFFF", "accent": "#1C1917", "text": "#1C1917", "muted": "#57534E", "badge_bg": "#E7E5E4", "badge_fg": "#1C1917"},
}

PRESETS: dict[str, tuple[int, int]] = {
    "xhs_3_4": (1080, 1440),
    "sq_1_1": (1080, 1080),
    "wx_cover": (900, 383),
    "poster_9_16": (1080, 1920),
    "card_16_9": (1280, 720),
}

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
)


def _hex_rgb(value: str) -> tuple[int, int, int]:
    raw = (value or "#FFFFFF").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(c * 2 for c in raw)
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _load_font(size: int):
    for fp in FONT_CANDIDATES:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(draw, text: str, font, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in (text or "").splitlines():
        if not para.strip():
            continue
        cur = ""
        for ch in para:
            cand = cur + ch
            box = draw.textbbox((0, 0), cand, font=font)
            if box[2] - box[0] > max_w and cur:
                lines.append(cur)
                cur = ch
            else:
                cur = cand
        if cur:
            lines.append(cur)
    return lines


def _read_spec(spec_path: str) -> dict:
    raw = sys.stdin.read() if spec_path == "-" else Path(spec_path).read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("输入 JSON 必须是对象。")
    return data


def _render_card_png(spec: dict, theme: dict[str, str], size: tuple[int, int], out_png: Path) -> None:
    if Image is None:
        raise RuntimeError("生成 PNG 需要安装 Pillow（pip install pillow），HTML 已正常生成。")
    w, h = size
    im = Image.new("RGB", (w, h), _hex_rgb(theme["bg"]))
    draw = ImageDraw.Draw(im)
    pad = max(48, int(w * 0.065))
    inner_r = max(24, int(w * 0.028))
    draw.rounded_rectangle([pad, pad, w - pad, h - pad], radius=inner_r, fill=_hex_rgb(theme["card"]))
    bar_h = max(14, int(h * 0.014))
    draw.rounded_rectangle([pad, pad, w - pad, pad + bar_h + 10], radius=inner_r, fill=_hex_rgb(theme["accent"]))

    cx = pad + max(42, int(w * 0.055))
    max_text_w = w - cx * 2
    y = pad + bar_h + max(46, int(h * 0.045))

    badge = str(spec.get("badge") or "").strip()
    if badge:
        f_badge = _load_font(max(24, int(w * 0.028)))
        bb = draw.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0] + 40, bb[3] - bb[1] + 22
        draw.rounded_rectangle([cx, y, cx + bw, y + bh], radius=bh // 2, fill=_hex_rgb(theme["badge_bg"]))
        draw.text((cx + 20 - bb[0], y + 11 - bb[1]), badge, font=f_badge, fill=_hex_rgb(theme["badge_fg"]))
        y += bh + max(28, int(h * 0.025))

    title = str(spec.get("title") or "").strip()
    f_title = _load_font(max(44, int(w * 0.068)))
    for ln in _wrap_text(draw, title, f_title, max_text_w):
        tb = draw.textbbox((0, 0), ln, font=f_title)
        draw.text((cx, y), ln, font=f_title, fill=_hex_rgb(theme["text"]))
        y += (tb[3] - tb[1]) + max(18, int(h * 0.015))

    subtitle = str(spec.get("subtitle") or "").strip()
    if subtitle:
        y += 8
        f_sub = _load_font(max(28, int(w * 0.036)))
        for ln in _wrap_text(draw, subtitle, f_sub, max_text_w):
            sb = draw.textbbox((0, 0), ln, font=f_sub)
            draw.text((cx, y), ln, font=f_sub, fill=_hex_rgb(theme["accent"]))
            y += (sb[3] - sb[1]) + 14

    bullets = [str(b).strip() for b in (spec.get("bullets") or []) if str(b).strip()]
    if bullets:
        y += max(22, int(h * 0.022))
        draw.line([(cx, y), (w - cx, y)], fill=_hex_rgb(theme["accent"]), width=3)
        y += max(24, int(h * 0.02))
        f_bul = _load_font(max(26, int(w * 0.032)))
        for b in bullets[:8]:
            for idx, ln in enumerate(_wrap_text(draw, ("• " if True else "") + b, f_bul, max_text_w)):
                if y > h - pad - 110:
                    break
                bb = draw.textbbox((0, 0), ln, font=f_bul)
                draw.text((cx + (0 if idx == 0 else 28), y), ln, font=f_bul, fill=_hex_rgb(theme["text"]))
                y += (bb[3] - bb[1]) + 16
            y += 6

    footer = str(spec.get("footer") or "").strip()
    if footer:
        f_foot = _load_font(max(22, int(w * 0.025)))
        fb = draw.textbbox((0, 0), footer, font=f_foot)
        fy = h - pad - (fb[3] - fb[1]) - 36
        draw.text((cx, fy), footer, font=f_foot, fill=_hex_rgb(theme["muted"]))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_png, format="PNG", optimize=True)


def cmd_render_card(spec_path: str, out_html: str, out_png: str = "") -> dict:
    spec = _read_spec(spec_path)
    theme_name = str(spec.get("theme") or "warm_bakery")
    theme = THEMES.get(theme_name, THEMES["warm_bakery"])
    preset = str(spec.get("preset") or "xhs_3_4")
    w, h = PRESETS.get(preset, PRESETS["xhs_3_4"])
    title = html.escape(str(spec.get("title") or ""))
    subtitle = html.escape(str(spec.get("subtitle") or ""))
    badge = html.escape(str(spec.get("badge") or ""))
    footer = html.escape(str(spec.get("footer") or ""))
    bullets_html = "".join(
        f'<li style="margin:0 0 18px 0;padding-left:18px;border-left:5px solid {theme["accent"]};line-height:1.55;">{html.escape(str(b))}</li>'
        for b in (spec.get("bullets") or []) if str(b).strip()
    )
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title or "社媒文字卡片"}</title>
</head>
<body style="margin:0;padding:0;background:{theme['bg']};font-family:'Microsoft YaHei','PingFang SC','Noto Sans CJK SC',sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;">
  <div style="width:{w}px;min-height:{h}px;box-sizing:border-box;padding:{int(w*0.065)}px;background:{theme['bg']};display:flex;">
    <div style="flex:1;background:{theme['card']};border-radius:32px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,0.10);display:flex;flex-direction:column;">
      <div style="height:18px;background:{theme['accent']};"></div>
      <div style="padding:56px 64px;flex:1;display:flex;flex-direction:column;">
        {f'<div style="display:inline-block;align-self:flex-start;padding:10px 26px;border-radius:999px;background:{theme["badge_bg"]};color:{theme["badge_fg"]};font-size:28px;font-weight:700;margin-bottom:28px;">{badge}</div>' if badge else ''}
        <h1 style="margin:0 0 22px 0;font-size:70px;line-height:1.22;color:{theme['text']};font-weight:800;">{title}</h1>
        {f'<p style="margin:0 0 34px 0;font-size:36px;line-height:1.45;color:{theme["accent"]};font-weight:600;">{subtitle}</p>' if subtitle else ''}
        {f'<ul style="list-style:none;margin:12px 0 32px 0;padding:28px 0 0 0;border-top:2px solid {theme["badge_bg"]};font-size:32px;color:{theme["text"]};">{bullets_html}</ul>' if bullets_html else ''}
        <div style="margin-top:auto;padding-top:28px;font-size:26px;color:{theme['muted']};">{footer}</div>
      </div>
    </div>
  </div>
</body>
</html>
"""
    hp = Path(out_html)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(doc, encoding="utf-8", newline="\n")
    result = {"ok": True, "action": "render-card", "html": str(hp), "theme": theme_name, "width": w, "height": h}
    if out_png:
        pp = Path(out_png)
        _render_card_png(spec, theme, (w, h), pp)
        result["png"] = str(pp)
        result["png_kb"] = round(pp.stat().st_size / 1024.0, 1)
    return result


def cmd_render_table(spec_path: str, out_html: str, out_png: str = "") -> dict:
    spec = _read_spec(spec_path)
    theme_name = str(spec.get("theme") or "warm_bakery")
    theme = THEMES.get(theme_name, THEMES["warm_bakery"])
    title = html.escape(str(spec.get("title") or "价目表 / 对比清单"))
    subtitle = html.escape(str(spec.get("subtitle") or ""))
    footer = html.escape(str(spec.get("footer") or ""))
    headers = [str(x) for x in (spec.get("headers") or ["项目", "说明", "价格"])]
    rows = spec.get("rows") or []
    th_html = "".join(
        f'<th style="text-align:left;padding:18px 20px;background:{theme["accent"]};color:#FFFFFF;font-size:26px;font-weight:700;">{html.escape(h)}</th>'
        for h in headers
    )
    tr_html = []
    for idx, row in enumerate(rows):
        row_bg = theme["card"] if idx % 2 == 0 else theme["bg"]
        cells = "".join(
            f'<td style="padding:18px 20px;border-bottom:1px solid #E5E7EB;font-size:25px;color:{theme["text"]};">{html.escape(str(c))}</td>'
            for c in row
        )
        tr_html.append(f'<tr style="background:{row_bg};">{cells}</tr>')
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>{title}</title></head>
<body style="margin:0;padding:40px;background:{theme['bg']};font-family:'Microsoft YaHei','PingFang SC',sans-serif;">
  <div style="max-width:1040px;margin:0 auto;background:{theme['card']};border-radius:24px;overflow:hidden;box-shadow:0 14px 36px rgba(0,0,0,0.08);padding:48px;">
    <h1 style="margin:0 0 12px 0;font-size:52px;color:{theme['text']};">{title}</h1>
    {f'<p style="margin:0 0 28px 0;font-size:26px;color:{theme["muted"]};">{subtitle}</p>' if subtitle else ''}
    <table style="width:100%;border-collapse:collapse;border-radius:14px;overflow:hidden;">
      <thead><tr>{th_html}</tr></thead>
      <tbody>{"".join(tr_html)}</tbody>
    </table>
    {f'<p style="margin:26px 0 0 0;font-size:22px;color:{theme["muted"]};">{footer}</p>' if footer else ''}
  </div>
</body>
</html>
"""
    hp = Path(out_html)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(doc, encoding="utf-8", newline="\n")
    result = {"ok": True, "action": "render-table", "html": str(hp), "rows": len(rows), "theme": theme_name}
    if out_png:
        flat_bullets = [" ｜ ".join(str(c) for c in row) for row in rows[:10]]
        card_spec = {
            "title": spec.get("title") or "价目表",
            "subtitle": spec.get("subtitle") or " ｜ ".join(headers),
            "badge": spec.get("badge") or "",
            "bullets": flat_bullets,
            "footer": spec.get("footer") or "",
        }
        pp = Path(out_png)
        _render_card_png(card_spec, theme, PRESETS["xhs_3_4"], pp)
        result["png"] = str(pp)
        result["png_kb"] = round(pp.stat().st_size / 1024.0, 1)
    return result


def cmd_render_wechat(spec_path: str, out_html: str) -> dict:
    """Generate 100% inline-CSS HTML safe to paste directly into WeChat Official Account editor."""
    spec = _read_spec(spec_path)
    theme_name = str(spec.get("theme") or "minimal_ink")
    theme = THEMES.get(theme_name, THEMES["minimal_ink"])
    accent = theme["accent"]
    title = html.escape(str(spec.get("title") or ""))
    lead = html.escape(str(spec.get("lead") or ""))
    blocks = []
    if title:
        blocks.append(
            f'<h1 style="margin:0 0 14px 0;font-size:22px;line-height:1.45;font-weight:700;color:#1F2937;">{title}</h1>'
        )
    if lead:
        blocks.append(
            f'<section style="margin:0 0 20px 0;padding:12px 16px;background:#F9FAFB;border-left:4px solid {accent};border-radius:4px;font-size:15px;line-height:1.75;color:#4B5563;">{lead}</section>'
        )
    for sec in spec.get("sections") or []:
        heading = html.escape(str(sec.get("heading") or ""))
        if heading:
            blocks.append(
                f'<h2 style="margin:26px 0 12px 0;padding-left:10px;border-left:4px solid {accent};font-size:17px;line-height:1.4;font-weight:700;color:#111827;">{heading}</h2>'
            )
        for para in sec.get("paragraphs") or []:
            txt = html.escape(str(para).strip())
            if txt:
                blocks.append(
                    f'<p style="margin:0 0 14px 0;font-size:15px;line-height:1.85;letter-spacing:0.4px;color:#333333;text-align:justify;">{txt}</p>'
                )
        if img_hint := str(sec.get("image_slot") or "").strip():
            blocks.append(
                f'<section style="margin:16px 0;padding:18px;border:1px dashed #D1D5DB;border-radius:8px;text-align:center;font-size:13px;color:#6B7280;background:#FAFAFA;">[配图位：{html.escape(img_hint)}]</section>'
            )
    if footer := str(spec.get("footer") or "").strip():
        blocks.append(
            f'<section style="margin:24px 0 0 0;padding-top:14px;border-top:1px solid #E5E7EB;font-size:13px;line-height:1.7;color:#6B7280;">{html.escape(footer)}</section>'
        )
    snippet = (
        '<section style="max-width:677px;margin:0 auto;padding:16px;background:#FFFFFF;'
        "font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;\">\n  "
        + "\n  ".join(blocks)
        + "\n</section>\n"
    )
    hp = Path(out_html)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(snippet, encoding="utf-8", newline="\n")
    return {"ok": True, "action": "render-wechat", "html": str(hp), "chars": len(snippet), "sections": len(spec.get("sections") or [])}


def cmd_validate_html(in_html: str, mode: str = "wechat") -> dict:
    content = Path(in_html).read_text(encoding="utf-8")
    errors = []
    if re.search(r"<script\b", content, re.I):
        errors.append("包含 <script> 标签，存在安全拦截风险，请删除。")
    if mode == "wechat":
        if re.search(r"<style\b", content, re.I):
            errors.append("公众号后台会自动过滤 <style> 标签，所有样式必须写进内联 style=\"...\"。")
        if re.search(r"<link\b", content, re.I):
            errors.append("公众号不支持外部 <link> 样式表，请改为内联样式。")
        if "style=" not in content:
            errors.append("未检测到内联 style 属性，粘贴到公众号后将丢失排版。")
    open_sec = len(re.findall(r"<section\b", content, re.I))
    close_sec = len(re.findall(r"</section>", content, re.I))
    if open_sec != close_sec:
        errors.append(f"<section> 标签未闭合（开 {open_sec} / 闭 {close_sec}）。")
    return {"ok": not errors, "action": "validate-html", "mode": mode, "chars": len(content), "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="本地卡片/价目表/公众号HTML与PNG渲染器（零外部 API）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_card = sub.add_parser("render-card")
    p_card.add_argument("spec")
    p_card.add_argument("--html", required=True)
    p_card.add_argument("--png", default="")

    p_tbl = sub.add_parser("render-table")
    p_tbl.add_argument("spec")
    p_tbl.add_argument("--html", required=True)
    p_tbl.add_argument("--png", default="")

    p_wx = sub.add_parser("render-wechat")
    p_wx.add_argument("spec")
    p_wx.add_argument("--html", required=True)

    p_val = sub.add_parser("validate-html")
    p_val.add_argument("html_file")
    p_val.add_argument("--mode", choices=("wechat", "h5"), default="wechat")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "render-card":
            res = cmd_render_card(args.spec, args.html, args.png)
        elif args.cmd == "render-table":
            res = cmd_render_table(args.spec, args.html, args.png)
        elif args.cmd == "render-wechat":
            res = cmd_render_wechat(args.spec, args.html)
        else:
            res = cmd_validate_html(args.html_file, args.mode)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    except Exception as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
