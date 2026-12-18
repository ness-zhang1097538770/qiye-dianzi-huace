import unittest

from scripts.check_output import check_output


class CheckOutputTest(unittest.TestCase):
    def test_counts_each_rule_independently(self):
        rules = [{"name": "用户", "max": 6}, {"name": "版位", "max": 7, "han_weight": 2}]
        result = check_output(["A1 雨伞！"], rules, 1)
        self.assertEqual(result["counts"][0]["长度"], {"逐字符": 6, "用户": 6, "版位": 8})
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("版位", result["errors"][0])

    def test_flags_quantity_and_normalized_duplicates(self):
        result = check_output(["雨伞 A", "雨伞Ａ！"], expected_count=3)
        self.assertEqual(len(result["errors"]), 2)

    def test_valid_candidates_need_no_platform_rule(self):
        self.assertEqual(check_output(["杯盖可拆洗", "500毫升容量"], expected_count=2)["errors"], [])

    def test_rejects_unusable_counting_rules(self):
        with self.assertRaises(ValueError):
            check_output(["雨伞"], [{"name": "版位", "max": 0}])

    def test_uses_real_line_breaks_and_length(self):
        result = check_output(["新品上市\n本周到货"], max_lines=1, max_line_length=3)
        self.assertEqual(len(result["errors"]), 3)
        self.assertEqual(check_output(["新品\n到货"], max_lines=2, max_line_length=2)["errors"], [])

    def test_applies_literal_checks_to_the_requested_item(self):
        terms = [{"index": 2, "required": ["500毫升"], "forbidden": ["保温12小时"]}]
        result = check_output(["新品", "新品 保温12小时"], terms=terms)
        self.assertEqual(len(result["errors"]), 2)
        self.assertEqual(check_output(["新品", "500毫升"], terms=terms)["errors"], [])

    def test_can_disable_duplicate_rule_when_not_required(self):
        self.assertEqual(check_output(["新品", "新品"], check_duplicates=False)["errors"], [])

    def test_global_forbidden_and_required_blocks(self):
        res = check_output(
            ["本店全网第一保温杯"],
            global_forbidden=["全网第一", "包治百病"],
            required_blocks=["不适合", "AI"],
        )
        self.assertEqual(len(res["errors"]), 3)
        ok = check_output(
            ["316不锈钢内胆，不适合装碳酸饮料。本内容由AI辅助生成。"],
            global_forbidden=["全网第一", "包治百病"],
            required_blocks=["不适合", "AI"],
        )
        self.assertEqual(ok["errors"], [])

    def test_detail_copy_profile_and_paragraph_limit(self):
        bad = check_output(["这款茶全网最低还能降血压。\n" + "字" * 90], profile="detail_copy", max_paragraph_chars=80)
        self.assertEqual(len(bad["errors"]), 3)
        # Negated warning wording should not false-trigger profile redlines
        good = check_output(["不写全网最低，也不承诺降血压，实测参数清晰。"], profile="detail_copy", max_paragraph_chars=80)
        self.assertEqual(good["errors"], [])

    def test_video_script_profile_speech_seconds(self):
        long_script = "这是一款面向社区餐饮门店老板的实操口播稿件" * 8
        res = check_output([long_script], profile="video_script", speech_seconds={"min": 5, "max": 20})
        self.assertTrue(any("秒" in err for err in res["errors"]))
        ok = check_output(["开店做活动别瞎降价，今天教你三招把老客拉回店里。"], profile="video_script", speech_seconds={"min": 3, "max": 15})
        self.assertEqual(ok["errors"], [])

    def test_live_and_ad_profiles_catch_domain_redlines(self):
        live_res = check_output(["今天直播间拍一发十，错过再等一年！"], profile="live_talk")
        self.assertEqual(len(live_res["errors"]), 2)
        ad_res = check_output(["投这个计划保证爆单、稳赚不赔！"], profile="ad_delivery")
        self.assertEqual(len(ad_res["errors"]), 2)

    def test_sentence_limit_phrase_repeats_and_countdown(self):
        long_sent = "这是一款面向社区实体店老板的实操直播间口播话术千万不要把单句写得太长导致主播念的时候一口气喘不上来。"
        res = check_output(
            [long_sent + "家人们看这里！家人们拍1号！家人们快抢！最后10秒！3、2、1上车！最后5单！"],
            profile="live_talk",
            max_sentence_chars=35,
        )
        joined = "\n".join(res["errors"])
        self.assertIn("单句上限", joined)
        self.assertIn("家人们", joined)
        self.assertIn("连续 3 句以上", joined)

    def test_dm_reply_profile_blocks_placeholders_and_tables(self):
        bad = check_output(
            ["你好，这款[价格]今天有活动。\n|项目|内容|\n|---|---|\n|报价|99元|"],
            profile="dm_reply",
            max_paragraph_chars=150,
        )
        joined = "\n".join(bad["errors"])
        self.assertIn("占位符", joined)
        self.assertIn("表格", joined)
        good = check_output(["你好，这款基础保养今天到店有立减，方便发下车型和年份我帮你核个准确报价吗？"], profile="dm_reply", max_paragraph_chars=150)
        self.assertEqual(good["errors"], [])

    def test_table_cell_limits_checks_each_column(self):
        table = "|环节|原句|手法|借鉴|\n|---|---|---|---|\n|开头|这是一句很长很长很长很长的话超过了十个字|反问|留人|"
        bad = check_output([table], table_cell_limits=[6, 10, 8, 8])
        self.assertEqual(len(bad["errors"]), 1)
        self.assertIn("第 2 列", bad["errors"][0])
        ok = check_output(["|环节|原句|手法|借鉴|\n|---|---|---|---|\n|开头|开业前三天进店领|钩子|给甜头|"], table_cell_limits=[6, 10, 8, 8])
        self.assertEqual(ok["errors"], [])

    def test_source_material_reconciliation_codex_6_cases(self):
        mat = "我卖手冲壶，199元，一场播一小时"
        self.assertEqual(check_output(["这把手冲壶，199元。"], profile="live_talk", source_material=mat)["errors"], [])
        self.assertTrue(check_output(["这把壶容量是800毫升。"], profile="live_talk", source_material=mat)["errors"])
        self.assertTrue(check_output(["我见过有人一次拿四个。"], profile="live_talk", source_material=mat)["errors"])
        self.assertTrue(check_output(["加我微信下单。"], profile="live_talk", source_material=mat)["errors"])
        self.assertTrue(check_output(["这把壶全网销量第一。"], profile="live_talk", source_material=mat)["errors"])
        self.assertTrue(check_output(["今天直播间有专属价。"], profile="live_talk", source_material=mat)["errors"])
        # Also catch童装 sample's 3 fabrications & benchmark price
        kids_mat = "主推纯棉卡通T恤，29块9一件，昨天有个宝妈一次买了6件说孩子出汗多，播3小时"
        self.assertEqual(check_output(["昨天有个宝妈一次拿了6件，说孩子出汗多，29块9一件。"], profile="live_talk", source_material=kids_mat)["errors"], [])
        bad_kids = check_output(
            ["咱们从90到130都有，我自己那件洗了好几次版型还在，平时实体店怎么也得四五十，明天同一时间再来。"],
            profile="live_talk",
            source_material=kids_mat,
        )
        self.assertGreaterEqual(len(bad_kids["errors"]), 4)

    def test_source_material_allows_bracket_story_slot_and_grounded_quote(self):
        # Thin-material template with [真事] slot (even after comma/colon) must NOT be flagged as invented story
        self.assertEqual(
            check_output(
                ["之前有个顾客做完跟我说[真事]。之前有个顾客跟我说，[真事]。"],
                profile="live_talk",
                source_material="全屋深度保洁",
            )["errors"],
            [],
        )
        # Time-axis table header "0-15-30-45-60-75-90分" must NOT be flagged as a clothing size range
        self.assertEqual(
            check_output(
                ["| 时间点（0-15-30-45-60-75-90分） | 环节 | 场控动作 |\n|---|---|---|\n| 0/15/30/45/60/75分 | 开场 | 挂链接 |"],
                profile="live_talk",
                source_material="汽车小保养套餐299元，播90分钟",
            )["errors"],
            [],
        )
        # Grounded baseline price (日常卖12 -> 平时单盒卖12) and grounded quote with added comma must pass
        fruit_mat = "鲜果切单盒日常卖12，直播专属价9.9，上周有个写字楼的姑娘买完说切的块大小刚好，吃着不用脏手"
        self.assertEqual(
            check_output(
                ["平时单盒卖12，今天直播间专属价9.9一盒。上周有个写字楼的姑娘买完说，切的块大小刚好，吃着不用脏手。"],
                profile="live_talk",
                source_material=fruit_mat,
            )["errors"],
            [],
        )

    def test_codex_adversarial_probes_unit_price_fulfillment_negation_and_table_seconds(self):
        mat = "我卖手冲壶，199元，一场播一小时"
        # 1. 199元 must NOT authorize 199毫升 (unit binding!)
        r_unit = check_output(["这把壶容量是199毫升。"], profile="live_talk", source_material=mat)
        self.assertTrue(r_unit["errors"], "199元不得放行199毫升")
        # 2. 199元 -> 299元 price alteration must be blocked!
        r_price = check_output(["今天这把壶299元。"], profile="live_talk", source_material=mat)
        self.assertTrue(r_price["errors"], "擅自改售价299元必须拦截")
        # 3. Ungrounded fulfillment/craft promises (包邮、当天现切、明天可取、可少糖、可换夹心) must be blocked!
        for line in ("这把壶给你包邮。", "草莓都是当天现切的。", "今天拍明天到店就能取。", "可以少放糖也可以换夹心。"):
            r_ful = check_output([line], profile="live_talk", source_material=mat)
            self.assertTrue(r_ful["errors"], f"未提供承诺必须拦截: {line}")
        # 4. Negated promo basis ("没有活动，没有优惠") must STILL block "专属价"!
        r_neg = check_output(
            ["今天直播间有专属价。"],
            profile="live_talk",
            source_material="我卖手冲壶，199元，没有活动，没有优惠，一场播一小时",
        )
        self.assertTrue(r_neg["errors"], "明说没有优惠仍写专属价必须拦截")
        # 5. Affirmative promo basis ("日常价219元，本次直播专属价199元") MUST pass!
        r_pos = check_output(
            ["今天直播间有专属价，199元。"],
            profile="live_talk",
            source_material="我卖手冲壶，日常价219元，本次直播专属价199元，一场播一小时",
        )
        self.assertEqual(r_pos["errors"], [])
        # 6. Table with 3-second line labeled as 80秒 MUST emit a hard error in errors!
        bad_tbl = "| 环节 | 口播句子 | 预计秒数 |\n|---|---|---|\n| 开场 | 欢迎来到直播间今天讲手冲壶。 | 80秒 |"
        r_tbl = check_output([bad_tbl], profile="live_talk", source_material=mat)
        self.assertTrue(any("实算仅 3 秒" in e for e in r_tbl["errors"]), f"3秒标80秒必须报错: {r_tbl}")


        # 7. Four-digit price ranges like "4000到8000" must NEVER be sliced into "000到800"!
        dental_mat = "种植牙价格单颗在4000到8000之间，暑期活动免检查费，门店在武侯区紫荆北路"
        r_dental = check_output(
            ["你好，种植牙单颗价格在4000到8000之间，具体看种植体和牙冠，现在有暑期活动免检查费。"],
            profile="dm_reply",
            source_material=dental_mat,
        )
        self.assertEqual(r_dental["errors"], [], f"4000到8000不得误报000到800: {r_dental}")

        # 8. Emoji/item sequence numbering "01-09" and editorial structure "2层/3层标题结构" must NOT false-positive,
        #    while fabricated product specs ("3层夹心", "90-130码") MUST still be caught!
        r_seq = check_output(
            ["按 01-09 编号导出 9 张表情包，正文采用 3 层标题结构和 2 层逻辑拆解。"],
            profile="headline_short",
            source_material="帮我把老板照片做成品牌表情包并写一篇获客长文",
        )
        self.assertEqual(r_seq["errors"], [], f"01-09 与 3层结构不应误报: {r_seq}")
        r_cake = check_output(
            ["这款生日蛋糕足足有 3 层芒果夹心，尺码 90-130码可选。"],
            profile="headline_short",
            source_material="社区烘焙店，卖草莓蛋糕128元",
        )
        self.assertTrue(r_cake["errors"], "编造3层夹心/90-130码必须继续拦截")


if __name__ == "__main__":
    unittest.main()
