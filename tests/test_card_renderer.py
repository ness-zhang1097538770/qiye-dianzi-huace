import json
import tempfile
import unittest
from pathlib import Path

from scripts.card_renderer import (
    Image,
    THEMES,
    cmd_render_card,
    cmd_render_table,
    cmd_render_wechat,
    cmd_validate_html,
)


class CardRendererTest(unittest.TestCase):
    def test_render_card_html_and_optional_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "card.json"
            spec.write_text(
                json.dumps(
                    {
                        "title": "春季保养套餐",
                        "subtitle": "换机油加机滤 工时费全免",
                        "badge": "到店专享",
                        "bullets": ["常规全合成机油 4 升装", "全车 18 项基础安全检查", "预约到店免排队"],
                        "footer": "仅限门店营业时间内使用，详询门店客服",
                        "theme": "vitality_orange",
                        "preset": "xhs_3_4",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_html = root / "card.html"
            out_png = str(root / "card.png") if Image is not None else ""
            res = cmd_render_card(str(spec), str(out_html), out_png)
            self.assertTrue(res["ok"])
            self.assertEqual((res["width"], res["height"]), (1080, 1440))
            html_txt = out_html.read_text(encoding="utf-8")
            self.assertIn("春季保养套餐", html_txt)
            self.assertIn(THEMES["vitality_orange"]["accent"], html_txt)
            if out_png:
                self.assertTrue(Path(out_png).is_file())
                self.assertGreater(res["png_kb"], 5)

    def test_render_table_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "menu.json"
            spec.write_text(
                json.dumps(
                    {
                        "title": "门店价目表",
                        "subtitle": "明码标价 · 到店现做",
                        "headers": ["品名", "规格", "售价"],
                        "rows": [["招牌盐面包", "单个", "12元"], ["芋泥麻薯软欧", "单个", "18元"]],
                        "theme": "warm_bakery",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_html = root / "menu.html"
            res = cmd_render_table(str(spec), str(out_html))
            self.assertTrue(res["ok"])
            self.assertEqual(res["rows"], 2)
            self.assertIn("招牌盐面包", out_html.read_text(encoding="utf-8"))

    def test_render_and_validate_wechat_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "wx.json"
            spec.write_text(
                json.dumps(
                    {
                        "title": "门店开业通知",
                        "lead": "本周六上午 9 点正式营业，欢迎周边邻居进店逛逛。",
                        "sections": [
                            {
                                "heading": "一、营业时间与地址",
                                "paragraphs": ["每天 09:00-21:00 营业，地址位于双林路 88 号。"],
                                "image_slot": "门店实拍门头横图 900x500",
                            }
                        ],
                        "footer": "本内容由 AI 辅助排版，发布前请核对营业时间与地址。",
                        "theme": "medical_trust",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out_html = root / "wx.html"
            res = cmd_render_wechat(str(spec), str(out_html))
            self.assertTrue(res["ok"])
            val = cmd_validate_html(str(out_html), mode="wechat")
            self.assertTrue(val["ok"], val["errors"])

            bad = root / "bad.html"
            bad.write_text("<style>p{color:red}</style><section>abc", encoding="utf-8")
            bad_val = cmd_validate_html(str(bad), mode="wechat")
            self.assertFalse(bad_val["ok"])
            self.assertGreaterEqual(len(bad_val["errors"]), 2)


if __name__ == "__main__":
    unittest.main()
