"""Check explicit, measurable requirements and 6 domain-specific redline profiles for one group of deliverables."""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path


NEGATION_CTX = re.compile(
    r"(?:不(?:要|得|许|能|用|写|说|含|可|保证)?|严禁|禁止|禁用|避免|杜绝|别(?:写|说|用)|删掉|替换|拒绝|反例|错写|踩线)[^。！？；\n]{0,16}$"
)
DOUBT_MATERIAL_CTX = re.compile(
    r"是否|确认|核实|请问|有没有|能不能|是不是|待确认|待核实|没(?:说|写|加|提|编|用|放)|未(?:提供|写|加|提|编|用|放)|不(?:要|能|得|许|编|写|加|提)|绝不|严禁|禁止|避免|删掉|删除"
)
COUNTDOWN_SENTENCE_RE = re.compile(r"(?:3[、,，\s]*2[、,，\s]*1|倒计时|最后\s*\d+\s*(?:秒|单|件|名|个)|还有\s*\d+\s*(?:秒|单|件))")
PLACEHOLDER_BRACKET_RE = re.compile(r"\[[^\]\n]{1,30}\]|【(?:待补充?|请填写?|这里填|替换|空位|待确认)[^】\n]{0,20}】")
ALL_BRACKETS_RE = re.compile(r"\[[^\]\n]*\]|【[^】\n]*】")
MD_TABLE_ROW_RE = re.compile(r"^\s*\|.+\|\s*$")
MD_TABLE_SEP_RE = re.compile(r"^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$")

SPEC_NUM_RE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(毫升|ml|ML|升|克|kg|公斤|斤|厘米|cm|毫米|mm|瓦|度|码|寸|层|遍|折)")
PRICE_NUM_RE = re.compile(r"(?<![\d.])(?:(\d+)\s*块\s*(\d)(?!\d)|(\d+(?:\.\d+)?)\s*(?:元|块钱?))")
UNIT_ALIASES = {"ml": "毫升", "kg": "公斤", "cm": "厘米", "mm": "毫米"}
NEGATED_SRC_CLAUSE_RE = re.compile(r"(?:没有|无|不搞|不做|不提供|不含|不包|别写|不要写|无任何|并非)[^，。！？；\n]{0,10}")
SIZE_RANGE_RE = re.compile(r"(?:从\s*)?(?<!\d)(\d{2,3})(?!\d)\s*(?:到|至|-|~|～)\s*(?<!\d)(\d{2,3})(?!\d)(?:\s*(?:码|号|cm|厘米|都有))?")
SIZE_CUE_RE = re.compile(r"尺码|码数|身高|体重|码|号|cm|厘米|都有|可选|体重|岁|斤")
TIME_AXIS_CTX_RE = re.compile(r"(?:时间点|分钟|分|秒|小时|轮|^\s*[-/～~]\s*\d+)")
BENCHMARK_PRICE_RE = re.compile(r"(?:平时|平常|外面|实体店|线下|去店里)[^，。！？\n]{0,14}?(?:得|要|卖|起码|至少|都是|怎么也得)\s*(?:[0-9一二两三四五六七八九十百千]+)(?:\s*(?:多|块|元))?")
OWN_EXP_RE = re.compile(r"(?:我自己|我本人|我家里?|亲测)[^，。！？\n]{0,12}?(?:用|洗|穿|喝|吃|涂|试)了\s*(?:好几|[0-9一二两三四五六七八九十]+)\s*(?:次|遍|天|周|个月|年)")
STORY_CLAIM_RE = re.compile(
    r"(?:(?:上周|前阵子|前几天|昨天|之前)有(?:个|位)|我(?:见过|遇到过|碰到过)有人|有(?:个|位)(?:老)?(?:客人|顾客|宝妈|大姐|老哥|大哥))[^，。！？\n]{0,20}"
)
EXCLUSIVE_PROMO_RE = re.compile(r"(?:直播间)?(?:专属价|专享价|福利价|特惠价|活动价|限时优惠|仅限今天)")
PROMO_BASIS_RE = re.compile(r"优惠|活动|原价|日常价|平时|专享|专属|立减|直降|特价|折扣|福利|促销|满减|券后|便宜")
NEXT_SCHEDULE_RE = re.compile(r"(?:明天|明晚|后天|下周)(?:同一时间|准时|继续开播|再来|晚上\s*\d+\s*点)")
SCHEDULE_BASIS_RE = re.compile(r"明天|明晚|后天|下周|每天|每晚|固定|同一时间|预告")
FULFILLMENT_RULES = (
    (re.compile(r"包邮|免运费|免费送货|免费上门|免费安装"), re.compile(r"包邮|免运费|免费送|免费上门|免费安装"), "履约/包邮承诺"),
    (re.compile(r"当天现(?:切|烤|做|泡|磨|采|摘)"), re.compile(r"现切|现烤|现做|现泡|现磨|现采|现摘|当天"), "现制工艺承诺"),
    (re.compile(r"(?:明天|次日|当天)(?:到店)?(?:就能|即可|可|可以)(?:取|拿|自提|送达|发货|到货)"), re.compile(r"明天|次日|当天取|当天发|自提|取货"), "取货/时效承诺"),
    (re.compile(r"(?:可以|支持|免费)(?:少放?糖|去冰|换夹心|换口味|加玻璃水|退换|定制)"), re.compile(r"少糖|少放糖|去冰|换夹心|换口味|玻璃水|退换|定制"), "定制/附加服务承诺"),
    (re.compile(r"(?:有效期|质保|保修)\s*\d+\s*(?:天|个月|年)"), re.compile(r"有效期|质保|保修"), "有效期/质保承诺"),
)

DOMAIN_PROFILES = {
    "detail_copy": {
        "label": "电商详情页与商品上架",
        "forbidden": [
            "全网最低", "全网第一", "全网销量第一", "销量第一", "行业第一", "口碑第一", "绝无仅有", "国家级", "最高级",
            "包治百病", "药到病除", "根治", "降血压", "降血糖", "抗癌", "永不复发",
            "加我微信", "扫码加微", "私信领",
        ],
    },
    "headline_short": {
        "label": "标题、短句与朋友圈",
        "forbidden": [
            "全网最低", "全网第一", "全网销量第一", "销量第一", "口碑第一", "国家级", "世界级", "最高级",
            "保证爆单", "保证涨粉", "必爆", "包上热门", "100%有效", "稳赚不赔",
            "包治百病", "药到病除",
        ],
    },
    "dm_reply": {
        "label": "私信回复与客服话术",
        "forbid_placeholders": True,
        "forbid_markdown_table": True,
        "forbidden": [
            "全网最低", "全网第一", "全网销量第一", "销量第一", "口碑第一", "绝对有效", "保证最低", "保证成交",
            "包治百病", "根治", "稳赚不赔", "100%有效",
        ],
    },
    "video_script": {
        "label": "短视频口播与音频脚本",
        "han_per_second": 4.2,
        "forbidden": [
            "全网最低", "全网第一", "全网销量第一", "销量第一", "国家级", "包治百病", "根治", "保证爆单",
            "稳赚不赔", "日入过万", "加我微信", "私聊领",
        ],
    },
    "live_talk": {
        "label": "直播话术与场控手卡",
        "han_per_second": 4.5,
        "default_max_phrase_repeats": {"家人们": 2},
        "default_forbid_consecutive_countdown": True,
        "forbidden": [
            "全网最低", "全网最低价", "史上最低", "全网第一", "全网销量第一", "销量第一", "行业第一", "口碑第一",
            "拍一发十", "错过再等一年", "绝对有效", "包治百病",
            "根治", "降三高", "保证赚钱", "稳赚不赔", "加我微信", "加微信", "扫码进群", "私信下单",
        ],
    },
    "ad_delivery": {
        "label": "广告投放与信息流计划",
        "forbidden": [
            "全网最低", "全网第一", "全网销量第一", "销量第一", "国家级", "世界级", "最高级",
            "错过再等一年", "不买就后悔", "保证爆单", "保证成交", "保证回本",
            "稳赚不赔", "日入过万", "零风险", "包治百病",
        ],
    },
}


def character_count(value, han_weight=1):
    return sum(han_weight if unicodedata.name(char, "").startswith("CJK UNIFIED IDEOGRAPH") else 1
               for char in value)


def duplicate_key(value):
    return "".join(char for char in unicodedata.normalize("NFKC", value).casefold()
                   if not char.isspace() and not unicodedata.category(char).startswith("P"))


def _has_affirmative_term(text_value, term):
    """Return True if term appears outside a negation/warning/anti-pattern context."""
    start = 0
    while True:
        idx = text_value.find(term, start)
        if idx < 0:
            return False
        before = text_value[max(0, idx - 22):idx]
        if not NEGATION_CTX.search(before):
            return True
        start = idx + len(term)


def _norm_unit(unit):
    return UNIT_ALIASES.get(unit.lower(), unit)


def _norm_price_set(text_value):
    nums = set(re.findall(r"\d+(?:\.\d+)?", text_value))
    for m in re.finditer(r"(\d+)\s*块\s*(\d)(?!\d)", text_value):
        nums.add(f"{m.group(1)}.{m.group(2)}")
    for n in list(nums):
        if n.endswith(".0"):
            nums.add(n[:-2])
    return nums


def reconcile_source_material(text_value, source_material):
    """Hard fact reconciliation against user's raw source_material: flag ungrounded specs+units, prices, fulfillment, stories, and promos."""
    if not source_material or not source_material.strip():
        return []
    # Keep a lightweight placeholder marker so template slots like "之前有个顾客说[真事]" are NOT mistaken for invented stories
    marked = ALL_BRACKETS_RE.sub("§PH§", text_value)
    visible = ALL_BRACKETS_RE.sub("", text_value)
    src = source_material
    # Strip explicitly negated clauses from source ("没有活动，没有优惠", "不包邮") before checking affirmative basis
    src_aff = NEGATED_SRC_CLAUSE_RE.sub("", src)
    src_norm = re.sub(r"[\s，。！？、；：,“”\"'（）()【】\[\]-]+", "", src)
    src_nums = _norm_price_set(src)
    src_spec_pairs = {(m.group(1), _norm_unit(m.group(2))) for m in SPEC_NUM_RE.finditer(src_aff)}
    issues = []

    def _in_doubt(pos, span=14):
        return bool(DOUBT_MATERIAL_CTX.search(visible[max(0, pos - span):pos + span]))

    # 1. Ungrounded spec / measurement numbers WITH unit binding (199元 CANNOT authorize 199毫升!)
    layout_spec_ctx = re.compile(
        r"出血|画布|尺寸|版面|幅面|成品|展架|易拉宝|门型|名片|折页|菜单|价目表|海报|卡券|优惠券|体验券|贴片|角标|Banner|banner|"
        r"A[345]|像素|px|dpi|边距|安全区|字号|宽|高|竖版|横版|对折|三折|[×xX*]\s*\d|\d\s*[×xX*]"
    )
    editorial_layer_ctx = re.compile(
        r"层级|标题|结构|目录|大纲|逻辑|维度|漏斗|架构|H[123]|小标题|模块|段落|信息|阅读|转化|内容|文章|框架|分类|排版|提纲|要点"
    )
    camera_angle_ctx = re.compile(
        r"角|角度|侧拍|俯拍|仰拍|平视|机位|镜头|光|布光|侧光|逆光|顺光|顶光|旋转|倾斜|斜拍|构图|透视|朝向|视角|侧面|正侧|微侧|多角度|全景|展示|环拍|转"
    )
    sop_pass_ctx = re.compile(r"核对|检查|复查|复验|排查|确认|通读|试听|试跑|重跑|过一|看一|刷一|审|校对|对比")
    for m in SPEC_NUM_RE.finditer(visible):
        num, unit = m.group(1), _norm_unit(m.group(2))
        if _in_doubt(m.start()):
            continue
        around = visible[max(0, m.start() - 24):m.end() + 24]
        # Industry-standard print/canvas/display dimensions (e.g. A4 210x297mm, card 90x54mm, 3mm bleed, 80x180cm stand) are NOT fabricated product specs
        if unit in ("毫米", "厘米") and layout_spec_ctx.search(around):
            continue
        # Article/SEO structural layers (e.g. "2层小标题", "3层结构") are NOT fabricated physical product layers (e.g. "3层夹心")
        if unit == "层" and editorial_layer_ctx.search(around):
            continue
        # Photography / camera / lighting / rotation angles (e.g. "45度侧拍", "90度俯拍", "360度展示") are NOT fabricated alcohol/temp specs
        if unit == "度" and camera_angle_ctx.search(around):
            continue
        # Workflow/SOP review counts (e.g. "核对 2 遍", "复查 1 遍") are NOT fabricated product specs
        if unit == "遍" and sop_pass_ctx.search(around):
            continue
        if (num, unit) not in src_spec_pairs:
            issues.append(f"素材里没有「{m.group(0)}」（数值与单位均须在素材中有依据），请删除或改方括号留空。")
            break

    # 1b. Ungrounded selling price numbers (199元 -> 299元 must be caught!),
    # while ignoring non-currency classifiers ("分 2 块区域/模块") and derived promo/margin math ("满299减50元", "毛利80元")
    non_money_kuai_before = re.compile(r"(?:分|这|那|共|含|拆|成|按|第|每|将|把|有)\s*$")
    non_money_kuai_after = re.compile(r"^\s*(?:区域|模块|内容|字段|板块|部分|数据|表|图|屏|信息|规则|功能|业务|清单|逻辑|维度|场景|核心|结构)")
    derived_promo_before = re.compile(r"(?:满\s*\d+(?:\.\d+)?\s*减|立减|直降|优惠|省|返现?|领?券|红包|毛利|净利|利润|差价|保本|到手|折后|补贴|让利|扣减|加价|建议|档位|阶梯|约|差|减)\s*$")
    derived_promo_after = re.compile(r"^\s*(?:优惠|券|红包|立减|满减|毛利|净利|利润|差价|补贴|减免|返现)")
    for m in PRICE_NUM_RE.finditer(visible):
        if _in_doubt(m.start()):
            continue
        raw_hit = m.group(0)
        before_txt = visible[max(0, m.start() - 16):m.start()]
        after_txt = visible[m.end():m.end() + 16]
        if raw_hit.endswith("块") and not raw_hit.endswith("块钱"):
            if non_money_kuai_before.search(before_txt) or non_money_kuai_after.search(after_txt):
                continue
        val = f"{m.group(1)}.{m.group(2)}" if m.group(1) else m.group(3)
        val_clean = val[:-2] if val.endswith(".0") else val
        if val not in src_nums and val_clean not in src_nums:
            if src_nums and (derived_promo_before.search(before_txt) or derived_promo_after.search(after_txt)):
                continue
            issues.append(f"素材里没有「{raw_hit}」这个价格，请核对是否改错售价或改方括号留空。")
            break

    # 2. Ungrounded size ranges (e.g. 从90到130都有 / 90-130码), ignoring time-axis schedules & zero-padded item indices like 01-09
    seq_index_ctx = re.compile(r"编号|序号|表情|贴纸|头像|图|款|组|张|套|页|步|条|个|项|第|命名|文件")
    for m in SIZE_RANGE_RE.finditer(visible):
        a, b = m.group(1), m.group(2)
        ctx_before = visible[max(0, m.start() - 16):m.start()]
        ctx_after = visible[m.end():m.end() + 24]
        # Skip zero-padded item sequence numbering like "01-09" / "01~12" (emoji sets, file naming, step indices)
        if a.startswith("0") or b.startswith("0"):
            continue
        if seq_index_ctx.search(ctx_before[-10:] + ctx_after[:10]) and not re.search(r"尺码|码数|身高|体重|cm|厘米", ctx_before[-10:] + m.group(0) + ctx_after[:10], re.I):
            continue
        # Skip time-axis ranges like "0-15-30-45-60分", "| 15-45min |", "| 15-30分 |", or "时间点（0-15-30..."
        if (re.search(r"(?:分|分钟|秒|小时|轮|min(?:s|ute|utes)?|sec(?:s)?|hr(?:s)?)(?![a-z])", ctx_after[:18], re.I)
                or re.match(r"^\s*[-/～~]\s*\d+", ctx_after)
                or re.search(r"(?:时间点|时间段|分钟|小时|时长|\d+[-/])$", ctx_before)):
            continue
        # Only flag bare "a-b" when it looks like a product/clothing size range (has "从...到..." or a size cue nearby)
        if not ("从" in m.group(0) or "到" in m.group(0) or SIZE_CUE_RE.search(ctx_before[-10:] + m.group(0) + ctx_after[:10])):
            continue
        if _in_doubt(m.start()):
            continue
        if a not in src_nums and b not in src_nums:
            issues.append(f"素材里没有「{m.group(0)}」这个尺码/区间，请删除或改方括号留空。")
            break

    # 3. Fabricated external benchmark price (e.g. 平时去店里怎么也得一百多)
    for m in BENCHMARK_PRICE_RE.finditer(visible):
        if _in_doubt(m.start()) or m.group(0)[:6] in src:
            continue
        # Grounded if the exact numeric price is in source_material alongside a baseline/price cue (e.g. 日常卖12 -> 平时单盒卖12)
        price_nums = re.findall(r"\d+(?:\.\d+)?", m.group(0))
        if price_nums and any(n in src_nums for n in price_nums) and re.search(
            r"日常|原价|平时|门市|店里|线下|实体|单卖|正常|单盒|单件|单次|市场价", src
        ):
            continue
        issues.append(f"素材未提供外部比价，疑似编造市场价「{m.group(0)}」。")
        break

    # 4. Fabricated personal experience (e.g. 我自己那件洗了好几次)
    for m in OWN_EXP_RE.finditer(visible):
        if not _in_doubt(m.start()) and m.group(0)[:6] not in src:
            issues.append(f"素材未提供个人实测经历，疑似编造「{m.group(0)}」。")
            break

    # 5. Fabricated customer story (e.g. 我见过有人一次拿四个 / 上周有位宝妈买了两件)
    for m in STORY_CLAIM_RE.finditer(marked):
        snippet = m.group(0)
        # Template slot like "之前有个顾客做完跟我说[真事]" or "之前有个顾客跟我说，[真事]" is explicitly left blank, not fabricated
        if "§PH§" in snippet or "§PH§" in marked[m.end():m.end() + 8]:
            continue
        clean_snip = snippet.replace("§PH§", "")
        if bool(DOUBT_MATERIAL_CTX.search(marked[max(0, m.start() - 14):m.start() + 14])):
            continue
        # Direct overlap check (ignoring punctuation differences like extra comma)
        snip_norm = re.sub(r"[\s，。！？、；：,“”\"'（）()【】\[\]-]+", "", clean_snip)
        if len(snip_norm) >= 6 and (snip_norm in src_norm or any(
            snip_norm[i:i + 6] in src_norm for i in range(0, len(snip_norm) - 5)
        )):
            continue
        # Check if core anchor words or numbers from the story exist in source_material
        anchors = [w for w in (
            "宝妈", "大姐", "老哥", "大哥", "客人", "顾客", "老客", "朋友",
            "姑娘", "小姐姐", "小伙", "阿姨", "叔叔", "小朋友", "客户", "买家", "邻居", "同事",
        ) if w in clean_snip]
        story_nums = re.findall(r"\d+|[一二两三四五六七八九十]+", clean_snip)
        has_anchor = any(a in src for a in anchors)
        has_num = any(n in src for n in story_nums) if story_nums else False
        if not (has_anchor and (has_num or not story_nums)):
            issues.append(f"素材里没有对应顾客原话，疑似编造顾客故事「{clean_snip}」。")
            break

    # 6. Ungrounded exclusive promo wording (negation-aware: "没有活动，没有优惠" does NOT authorize 专属价!)
    for m in EXCLUSIVE_PROMO_RE.finditer(visible):
        if not _in_doubt(m.start()) and not PROMO_BASIS_RE.search(src_aff):
            issues.append(f"素材未提供优惠活动依据，不得把普通售价写成「{m.group(0)}」。")
            break

    # 7. Ungrounded next-stream schedule promise (e.g. 明天同一时间再来)
    for m in NEXT_SCHEDULE_RE.finditer(visible):
        if not _in_doubt(m.start()) and not SCHEDULE_BASIS_RE.search(src_aff):
            issues.append(f"素材未提供下次开播安排，不得自行承诺「{m.group(0)}」。")
            break

    # 8. Ungrounded fulfillment / craft / service commitments (包邮、当天现切、明天可取、可少糖、质保X个月等)
    for pat, basis_pat, label in FULFILLMENT_RULES:
        for m in pat.finditer(visible):
            before = visible[max(0, m.start() - 16):m.start()]
            if _in_doubt(m.start()) or NEGATION_CTX.search(before):
                continue
            if not basis_pat.search(src_aff):
                issues.append(f"素材未提供{label}，不得自行承诺「{m.group(0)}」。")
                break

    return issues


def calculate_table_seconds(text_value, rate=4.5):
    """Deterministically calculate exact spoken seconds (han_count / rate) and flag declared-vs-actual mismatches."""
    lines = text_value.splitlines()
    han_re = re.compile(r"[\u4e00-\u9fff]")
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                block.append(lines[i])
                i += 1
            if block and "秒" in block[0] and not MD_TABLE_SEP_RE.match(block[0]):
                hdr = [c.strip() for c in block[0].strip().strip("|").split("|")]
                sc = next((idx for idx, h in enumerate(hdr) if "秒" in h), None)
                tc = next((idx for idx, h in enumerate(hdr) if re.search(r"口播|话术|台词|念|文案|内容", h)), None)
                if sc is not None and tc is not None:
                    entries = []
                    for ln in block[1:]:
                        if MD_TABLE_SEP_RE.match(ln):
                            continue
                        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                        if len(cells) != len(hdr) or len(cells) <= max(sc, tc):
                            continue
                        if re.search(r"合计|总计|总时长", cells[0]):
                            continue
                        han_cnt = len(han_re.findall(cells[tc]))
                        nums = re.findall(r"\d+", cells[sc])
                        declared = int(nums[-1]) if nums else None
                        if cells[0] or declared is not None:
                            entries.append({
                                "环节": cells[0] or f"第{len(entries)+1}行",
                                "汉字数": han_cnt,
                                "标注秒数": declared,
                            })
                        elif entries:
                            entries[-1]["汉字数"] += han_cnt
                    if entries:
                        total_sec = 0
                        summed_declared = 0
                        total_han = 0
                        table_errors = []
                        for row_item in entries:
                            hc = row_item["汉字数"]
                            total_han += hc
                            raw_est = hc / max(1.0, rate)
                            sec = max(1, round(raw_est)) if hc else 0
                            row_item["实算秒数"] = sec
                            total_sec += sec
                            decl = row_item["标注秒数"]
                            if decl is not None:
                                summed_declared += decl
                                if hc >= 4 and abs(decl - raw_est) > max(2.5, raw_est * 0.35):
                                    table_errors.append(
                                        f"表格「{row_item['环节']}」标注 {decl} 秒，但该行 {hc} 汉字按 {rate} 字/秒实算仅 {sec} 秒。"
                                    )
                        if total_han >= 20 and summed_declared > 0:
                            summed_est = total_han / max(1.0, rate)
                            if abs(summed_declared - summed_est) > max(5.0, summed_est * 0.25):
                                table_errors.insert(
                                    0,
                                    f"整表各行标注秒数之和为 {summed_declared} 秒，但 {total_han} 汉字按 {rate} 字/秒实算仅 {total_sec} 秒。",
                                )
                        return {"语速": rate, "合计秒数": total_sec, "逐行": entries, "校验报错": table_errors}
        else:
            i += 1
    return None


def check_output(items, limits=(), expected_count=None, *, check_duplicates=True, max_lines=None,
                 max_line_length=None, terms=(), global_forbidden=(), required_blocks=(),
                 profile=None, max_paragraph_chars=None, speech_seconds=None,
                 max_sentence_chars=None, max_phrase_repeats=None,
                 forbid_consecutive_countdown=None, forbid_placeholders=None,
                 forbid_markdown_table=None, table_cell_limits=None,
                 source_material=None):
    if not isinstance(items, list) or not all(isinstance(item, str) and item.strip() for item in items):
        raise ValueError("items 必须是非空文本的列表。")
    if expected_count is not None and (type(expected_count) is not int or expected_count < 0):
        raise ValueError("expected_count 必须是非负整数。")
    if not isinstance(limits, (tuple, list)):
        raise ValueError("limits 必须是列表。")
    for rule in limits:
        if (not isinstance(rule, dict) or not isinstance(rule.get("name"), str) or not rule["name"].strip()
                or type(rule.get("max")) is not int or rule["max"] < 1
                or type(rule.get("han_weight", 1)) is not int or rule.get("han_weight", 1) not in (1, 2)):
            raise ValueError("每个口径需要 name、正整数 max，可选 han_weight 只能填 1 或 2。")
    if len({rule["name"] for rule in limits}) != len(limits):
        raise ValueError("计数口径名称必须不同。")
    if type(check_duplicates) is not bool:
        raise ValueError("check_duplicates 必须是布尔值。")
    if any(value is not None and (type(value) is not int or value < 1)
           for value in (max_lines, max_line_length, max_paragraph_chars, max_sentence_chars)):
        raise ValueError("行数、单行长度、单段字数和单句字数上限必须是正整数。")
    if max_phrase_repeats is not None:
        if (not isinstance(max_phrase_repeats, dict)
                or not all(isinstance(k, str) and k.strip() and type(v) is int and v >= 0
                           for k, v in max_phrase_repeats.items())):
            raise ValueError("max_phrase_repeats 需为对象，键为非空词组、值为非负整数上限。")
    if table_cell_limits is not None:
        if (not isinstance(table_cell_limits, (tuple, list)) or not table_cell_limits
                or not all(v is None or (type(v) is int and v >= 1) for v in table_cell_limits)):
            raise ValueError("table_cell_limits 需为正整数（或 null 跳过该列）组成的列表。")
    if profile is not None and profile not in DOMAIN_PROFILES:
        raise ValueError(f"不支持的行业模板 profile：{profile}，可选：{', '.join(DOMAIN_PROFILES)}。")
    if speech_seconds is not None:
        if (not isinstance(speech_seconds, dict)
                or type(speech_seconds.get("max")) is not int or speech_seconds["max"] < 1
                or (speech_seconds.get("min") is not None and (type(speech_seconds["min"]) is not int or speech_seconds["min"] < 1))):
            raise ValueError("speech_seconds 需为对象，包含正整数 max（可选正整数 min、数值 rate）。")
    if not isinstance(terms, (tuple, list)):
        raise ValueError("terms 必须是列表。")
    if not isinstance(global_forbidden, (tuple, list)) or not all(isinstance(v, str) and v.strip() for v in global_forbidden):
        raise ValueError("global_forbidden 必须是非空文本的列表。")
    if not isinstance(required_blocks, (tuple, list)) or not all(isinstance(v, str) and v.strip() for v in required_blocks):
        raise ValueError("required_blocks 必须是非空文本的列表。")
    terms_by_item = {}
    for rule in terms:
        if not isinstance(rule, dict) or type(rule.get("index")) is not int or not 1 <= rule["index"] <= len(items):
            raise ValueError("文字检查的 index 必须对应一条实际输出（从 1 开始）。")
        for key in ("required", "forbidden"):
            values = rule.get(key, [])
            if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
                raise ValueError("required 和 forbidden 必须是非空文本的列表。")
        terms_by_item.setdefault(rule["index"], []).append(rule)

    profile_cfg = DOMAIN_PROFILES.get(profile) if profile else None
    profile_forbidden = list(profile_cfg["forbidden"]) if profile_cfg else []
    eff_phrase_repeats = dict((profile_cfg or {}).get("default_max_phrase_repeats") or {})
    if max_phrase_repeats:
        eff_phrase_repeats.update(max_phrase_repeats)
    eff_countdown = (
        forbid_consecutive_countdown
        if forbid_consecutive_countdown is not None
        else bool((profile_cfg or {}).get("default_forbid_consecutive_countdown"))
    )
    eff_placeholders = (
        forbid_placeholders
        if forbid_placeholders is not None
        else bool((profile_cfg or {}).get("forbid_placeholders"))
    )
    eff_md_table = (
        forbid_markdown_table
        if forbid_markdown_table is not None
        else bool((profile_cfg or {}).get("forbid_markdown_table"))
    )

    errors, rows, seen = [], [], {}
    if expected_count is not None and expected_count != len(items):
        errors.append(f"需要 {expected_count} 条，实际 {len(items)} 条。")
    combined = "\n".join(items)
    for block in required_blocks:
        if block not in combined:
            errors.append(f"整组交付缺少必留模块或标识「{block}」。")
    for index, item in enumerate(items, 1):
        if check_duplicates and (key := duplicate_key(item)):
            if key in seen:
                errors.append(f"第 {index} 条与第 {seen[key]} 条仅有空格、标点或大小写等差别。")
            else:
                seen[key] = index
        counts = {"逐字符": character_count(item)}
        for rule in limits:
            count = character_count(item, rule.get("han_weight", 1))
            counts[rule["name"]] = count
            if count > rule["max"]:
                errors.append(f"第 {index} 条按「{rule['name']}」计 {count}，超过上限 {rule['max']}。")
        if max_lines or max_line_length:
            lines = item.splitlines()
            if max_lines and len(lines) > max_lines:
                errors.append(f"第 {index} 条有 {len(lines)} 行，超过上限 {max_lines}。")
            if max_line_length:
                for line_number, line in enumerate(lines, 1):
                    if len(line) > max_line_length:
                        errors.append(f"第 {index} 条第 {line_number} 行有 {len(line)} 字符，超过上限 {max_line_length}。")
        if max_paragraph_chars:
            for p_idx, para in enumerate([p.strip() for p in re.split(r"\n+", item) if p.strip()], 1):
                plen = character_count(para)
                if plen > max_paragraph_chars:
                    errors.append(f"第 {index} 条第 {p_idx} 段共 {plen} 字，超过单段上限 {max_paragraph_chars} 字。")
        if max_sentence_chars:
            for s_idx, sent in enumerate([s.strip() for s in re.split(r"[。！？!?；;\n]+", item) if s.strip()], 1):
                slen = character_count(sent)
                if slen > max_sentence_chars:
                    errors.append(f"第 {index} 条第 {s_idx} 句共 {slen} 字，超过单句上限 {max_sentence_chars} 字。")
        for phrase, max_rep in eff_phrase_repeats.items():
            cnt = item.count(phrase)
            if cnt > max_rep:
                errors.append(f"第 {index} 条重复出现「{phrase}」{cnt} 次，超过上限 {max_rep} 次。")
        if eff_countdown:
            sents = [s.strip() for s in re.split(r"[。！？!?；;\n]+", item) if s.strip()]
            streak = 0
            for sent in sents:
                if COUNTDOWN_SENTENCE_RE.search(sent):
                    streak += 1
                    if streak >= 3:
                        errors.append(f"第 {index} 条出现连续 3 句以上高压倒计时催单句式。")
                        break
                else:
                    streak = 0
        if eff_placeholders:
            m_ph = PLACEHOLDER_BRACKET_RE.search(item)
            if m_ph:
                errors.append(f"第 {index} 条包含未填完的占位符「{m_ph.group(0)}」，不可直接发送。")
        if eff_md_table and any(MD_TABLE_ROW_RE.match(ln) for ln in item.splitlines()):
            errors.append(f"第 {index} 条混入了 Markdown 表格符号，不符合纯文本直接复制要求。")
        if table_cell_limits:
            t_lines = [ln for ln in item.splitlines() if MD_TABLE_ROW_RE.match(ln)]
            data_row_idx = 0
            for raw_ln in t_lines:
                if MD_TABLE_SEP_RE.match(raw_ln):
                    continue
                data_row_idx += 1
                if data_row_idx == 1:
                    continue  # skip header row
                cells = [c.strip() for c in raw_ln.strip().strip("|").split("|")]
                for c_idx, cell_lim in enumerate(table_cell_limits):
                    if cell_lim is None or c_idx >= len(cells):
                        continue
                    clen = character_count(cells[c_idx])
                    if clen > cell_lim:
                        errors.append(
                            f"第 {index} 条表格第 {data_row_idx - 1} 行第 {c_idx + 1} 列共 {clen} 字，超过单元格上限 {cell_lim} 字。"
                        )
        if speech_seconds:
            rate = float(speech_seconds.get("rate") or (profile_cfg or {}).get("han_per_second") or 4.2)
            spoken = re.sub(r"[\s，。！？；：、“”‘’（）()\[\]【】\-—…,.!?;:]+", "", item)
            est_sec = round(len(spoken) / max(1.0, rate), 1)
            counts["预估口播秒数"] = est_sec
            if est_sec > speech_seconds["max"]:
                errors.append(f"第 {index} 条按 {rate} 字/秒约需 {est_sec} 秒，超过上限 {speech_seconds['max']} 秒。")
            if speech_seconds.get("min") and est_sec < speech_seconds["min"]:
                errors.append(f"第 {index} 条按 {rate} 字/秒仅 {est_sec} 秒，低于下限 {speech_seconds['min']} 秒。")
        if profile in ("live_talk", "video_script") and "|" in item and "秒" in item:
            tbl_rate = float((speech_seconds or {}).get("rate") or (profile_cfg or {}).get("han_per_second") or 4.5)
            tbl_calc = calculate_table_seconds(item, tbl_rate)
            if tbl_calc:
                counts["表格逐行实算秒数"] = tbl_calc
                for t_err in tbl_calc.get("校验报错") or []:
                    errors.append(f"第 {index} 条口播秒数核验未通过：{t_err}")
        for word in profile_forbidden:
            if _has_affirmative_term(item, word):
                errors.append(f"第 {index} 条命中「{profile_cfg['label']}」行业红线词「{word}」。")
        for word in global_forbidden:
            if word in item:
                errors.append(f"第 {index} 条命中全局禁用红线词「{word}」。")
        if source_material:
            for m_err in reconcile_source_material(item, source_material):
                errors.append(f"第 {index} 条素材对账未通过：{m_err}")
        for rule in terms_by_item.get(index, []):
            for term in rule.get("required", []):
                if term not in item:
                    errors.append(f"第 {index} 条缺少要求原样保留的「{term}」。")
            for term in rule.get("forbidden", []):
                if term in item:
                    errors.append(f"第 {index} 条含明确禁用的「{term}」。")
        rows.append({"序号": index, "长度": counts})
    return {"counts": rows, "errors": errors}


def check_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("输入必须是 JSON 对象。")
    return check_output(**payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-", help="UTF-8 JSON，- 为标准输入")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig") if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = check_payload(json.loads(raw))
    except (OSError, TypeError, ValueError) as error:
        print(json.dumps({"errors": [str(error)]}, ensure_ascii=True))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
