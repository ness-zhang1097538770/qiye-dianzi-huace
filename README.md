# 电子画册｜企业宣传翻页画册排版导出PDF

> 一个 WorkBuddy / SkillHub Agent Skill：把公司简介、资质证书、产品服务、团队照片、客户案例等散料，排成多页翻页式企业宣传电子画册，支持在线翻页、导出 PDF、生成分享链接和引流码。

- **技能标识**：`@dianlaoshi/qiye-dianzi-huace`
- **版本**：1.0.0
- **来源**：[SkillHub](https://skillhub.cn)（发布者 dianlaoshi）
- **许可证**：MIT

## 能做什么

把老板手头的散料排成一份能翻页、能扫码、能导 PDF 的企业宣传电子画册，客户扫码就能看全公司实力。

- 按用途（招商 / 展会 / 官网下载 / 门店扫码）定六大板块顺序与页数
- 逐页排版配文配图，每页一个主题、默认不超过 150 字
- 缺的板块插占位页并出补料清单，**绝不编造**资质、荣誉、案例、数据、价格、年限
- 有现成 PDF / PPT / Word / 图片时先提取归类再转翻页画册
- 交付在线翻页链接、可扫的二维码图片、PDF 导出说明
- 广告法违禁词、绝对化用语的合规替换自查

## 能力边界

只做画册内容排版与翻页导出，**不做**广告投放文案、落地页出价设置、印刷下单和海报设计。

## 安装

```bash
# 用 SkillHub CLI（安装到当前 Agent 的 skills 目录）
skillhub install qiye-dianzi-huace --namespace dianlaoshi --dir ~/.workbuddy/skills/

# 或把本仓库 clone 后，将 SKILL.md 及 references/ scripts/ tests/ 一起放到
# ~/.workbuddy/skills/qiye-dianzi-huace/ 下
```

## 目录结构

```
.
├── SKILL.md                          # 技能主文件：触发条件、流程、红线、交付规范
├── _meta.json                        # 技能元数据
├── references/                       # 按场景读取的参考资料
│   ├── domestic-industry-recipes.md  # 国内8大行业视觉与转化配方
│   ├── export-paste-steps.md         # 导出PDF与粘贴到各平台步骤
│   ├── industry-block-order.md       # 国内8大行业板块顺序与避坑表
│   ├── platform-page-specs.md        # 国内平台画册页数与字数口径表
│   ├── redline-replace.md            # 广告法违禁词与合规替换表
│   └── 场景与交付示例.md              # 输入条件与完整交付样例
├── scripts/                          # 本地可执行工具（零外部密钥）
│   ├── card_renderer.py              # 卡片/价目表/公众号HTML与PNG渲染器
│   └── check_output.py               # 字数条数行数与禁用词机械检查
└── tests/                            # 脚本单元测试
```

## 本地工具脚本

无需任何外部 API Key，全部本地运行：

```bash
# 渲染大字报/文字卡片/封面（HTML + 可选 PNG）
python scripts/card_renderer.py render-card spec.json --html card.html --png card.png

# 渲染菜单/价目表/对比清单
python scripts/card_renderer.py render-table spec.json --html menu.html --png menu.png

# 生成可直接粘贴进公众号后台的纯内联 CSS HTML
python scripts/card_renderer.py render-wechat spec.json --html wechat.html

# 校验公众号/H5 HTML 是否含会被过滤的标签
python scripts/card_renderer.py validate-html wechat.html --mode wechat

# 交付机械自查（字数、条数、行数、禁用词等）
python scripts/check_output.py candidates.json
```

渲染 PNG 需要 Pillow（`pip install pillow`）；不装也能正常生成 HTML。

## 安全说明

本仓库内容为从 SkillHub 安装的原样技能文件，安装前已做审计：无网络外联、无凭据读取、无 `subprocess`/`eval`/`exec`、无破坏性文件操作，并通过 SkillHub 平台签名校验（issuer `skillhub.cn`，`content_hash_match: true`）。

> 文中提到的平台、软件与工具名称仅用于说明适用场景或素材来源，与相关公司无合作、授权或代理关系。
