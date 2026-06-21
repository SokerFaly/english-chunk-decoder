# pipeline/ — 离线打分管线(Phase 1)

把 **CMUdict(发音)** + **词频** 变成 app 用的两份衍生数据:对每个高频词,用它**真实的发音**验证"哪段拼写在这个词里确实读那个音",据此决定高亮 / ⚠ 提示 / 普通文字。

> 核心纪律:**正确性第一**。任何高亮都必须被这个词的真实发音验证过;对不准、对齐不确定、词典没有的,一律留普通文字(安全网)。

---

## 怎么跑

```bash
cd pipeline
python -m venv .venv && .venv/Scripts/activate    # Windows;mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python build.py            # 生成 ../data/chunks.json 和 ../data/word_chunks.json
pytest                     # 跑 golden 测试(nation / restriction / make / word / red ...)
```

可反复跑(幂等):`seed_chunks.json` 是词块**种子清单**(只读输入),`build.py` 每次重新计算并覆盖 `data/` 下两个文件。以后带人工审核过的反馈 / override,改 `seed_chunks.json` 或 `config.py` 阈值后重跑即可。

阈值集中在 **`config.py`**(`CONSISTENCY_CONFIRMED` 等),先取保守默认,后续按反馈标定。

---

## 数据源(见根目录 `NOTICE`)

| 用途 | 来源 | 说明 |
|---|---|---|
| 发音 | **CMUdict** | 经 `cmudict` PyPI 包获取(BSD-2-Clause,北美 ARPABET)。等同 D6 的 CMUdict,免去脆弱的手工下载;**不把原始词典打进 app**,只发布衍生数据。 |
| 词频 | **wordfreq** | D6 明确认可的 SUBTLEX-US 备选(`wordfreq` 含美音 Zipf,体量小、可复现)。词频表本身不进 app。 |

> 偏离说明:D6/§3 原文写"下载 CMUdict + SUBTLEX-US"。这里改用 `cmudict` 包(即 CMUdict 本体)+ `wordfreq`(D6 认可备选),纯属**可复现性**考虑——pip 装好即可跑,无需手工抓取/解析。若要严格用 SUBTLEX-US 原表,把 `build.py:build_corpus()` 里的 `zipf_frequency` 换成读 SUBTLEX 即可,其余不变。

---

## 算法(为什么可信)

1. **字母↔音素对齐**(`align.py` + `graphemes.py`)
   用动态规划把一个词的**字母**切成 grapheme,对齐到它**真实的 CMUdict 音素串**,要求**每个字母、每个音素都被消费**。`graphemes.py` 是 grapheme→允许音素 的知识表;真实发音是硬约束,所以乱配几乎不可能成立。**对不上 → 整词跳过**(安全网,约 4% 词)。
   对齐还做**歧义检测**:只有当**所有最优对齐**对某段字母的边界与音素都一致时,才认这段"干净可判定";否则该段算不确定、不高亮。

2. **逐块全局打分**(`build.py: compute_stats`)
   对每个种子块,在全语料按词频加权统计:`consistency = P(意图读音 | 该块, 该位置)`、`coverage`、`support`(多少不同词印证)。
   - 位置:辅音块/合一音/词尾稳定音节/辅音-le **不锁词首**,纯按发音验证(满足"str/tr 可在词中"的要求);其余沿用种子位置。
   - magic-e 只在**重读**长元音位计分(不让 -ate/-ive 这种弱读尾把分数稀释)。
   - r 控元音只在"后面不是元音字母"的环境计分(排除 fire/spirit)。

3. **定 status**
   - `confirmed`:`consistency ≥ 阈值` 且 `support / coverage` 达标 → 进高亮库。
   - `excluded`:种子里标的**滑头拼写**(ea/ou/ow/oo/ie/ear/ough/gh/re/ate)→ 只作 ⚠ 提示,给常见读音。
   - `candidate`:意图读音太罕见/不稳(如 rime `ed` 实为过去式 /t,d/,一致性仅 0.02)→ **不进高亮库**(于是 "red" 里 `ed` 不会高亮、不会挤掉 `re` 的 ⚠)。

   > 关键:全局 status 只决定"哪些块够格进牌库";**每个词高亮前还会用这个词的发音再验一次**。所以即便某块全局一致性中等(magic-e ~0.65),也只在确实读对的词里高亮。

4. **逐词切分**(`build.py: segment_word`)
   对每个高频词:找出所有"本词验证通过"的 confirmed 块 + magic-e → 加权区间调度选**不重叠、最大覆盖**的一组上色;magic-e 的中间辅音保持普通(不吞进块);剩下空隙里出现的滑头拼写 → ⚠(只填没被可靠块占用的字母,所以可靠块优先、滑头不抢占);其余 → 普通文字。

---

## 文件

```
config.py        阈值 / 语料规模(可调)
arpabet.py       ARPABET<->IPA 显示;IPA->ARPABET(读种子 ipa 用)
graphemes.py     grapheme -> 允许音素 的对齐知识表
align.py         DP 对齐 + 歧义检测(verify_span 是"本词验证"的入口)
build.py         主程序:打分 + 逐词切分 + 写 data/
seed_chunks.json 词块种子清单(只读输入;原 chunks.json)
tests/           golden 自动化测试
requirements.txt
```

## 输出

- `../data/chunks.json` —— 种子 schema 原样保留,填好 `consistency / coverage / support`,更新 `status`,刷新 excluded 块的 `readings`。
- `../data/word_chunks.json` —— 逐词验证切分(app 查这个);`warn` 段的读音/分类去 `chunks.json` 按 `id` 查,避免重复膨胀。
