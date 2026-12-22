# Claude Code 主核模型選擇：Fable 5.2 與 Opus 5.6

價格截至 2026-12-22（Opus 5.6 與 Sonnet 5.6 於 2026-12-21 發表），使用量量測為 2026-10-23 至 2026-11-02（2.4.0，於 Fable 5.1 上量測），使用前請查官方價目表。

[English](./cost.md) · [回到 README](../README.zh-TW.md)

Mitosis 只釘定子細胞（scout 用 `haiku`、worker 用 `sonnet`），主核（Master Nucleus）就是 `/model` 目前選的模型，在 Claude Code 上通常是 `fable`（Claude Fable 5.2）或 `opus`（Claude Opus 5.6）。下表為撰寫時（2026 年 12 月）Anthropic API 牌價，單位為美元／百萬 token；實際採用前請以官方價目頁為準。

| 階層 | 模型 | 輸入 | 輸出 | 快取讀取 | 相對 Opus 5.6 | 預設 effort |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| 主核 | `fable`（Claude Fable 5.2） | 8.00 | 40.00 | 0.20 | 2 倍 | `high` |
| 主核 | `opus`（Claude Opus 5.6） | 4.00 | 20.00 | 0.20 | 1 倍 | `medium` |
| Worker | `sonnet`（Claude Sonnet 5.6） | 2.00 | 10.00 | 0.10 | 0.5 倍 | `medium`（Mitosis 釘為 `medium`） |
| Scout | `haiku`（Claude Haiku 5.5） | 0.10 | 0.50 | 約 0.01 | 0.025 倍 | `medium`（Mitosis 釘為 `low`） |

- Opus 5.5 與 Sonnet 5.5 的價格和 5.6 相同。Sonnet 5.5 的預設 effort 是 `high`。
- Haiku 5.5 單次請求的提示超過 100,000 token 時（輸入、快取寫入與快取讀取合計），每一類 token 都以 5 倍計費：輸入／輸出為 0.50／2.50，快取讀取為 0.05。成本報表自 2.10.2 起逐請求套用。
- Anthropic 表示 Sonnet 5.6 比 Sonnet 5.5 做得更徹底，在其內部測試中，Claude Code 預設 effort 下的費用約高 10%。本外掛沒有量測這一點，worker 維持 `medium`。

### 換主核會改變什麼

- **單價差 2 倍。** Fable 5.2 的輸入／輸出為 8／40，Opus 5.6 為 4／20；1 小時快取寫入則是 16 對 8。在 token 數相同的前提下，同樣的對話在 Fable 上約貴 2 倍。在 Mitosis 架構下這個倍率只作用在主核的部分（規劃、拆解、審查 diff、整合）；scout 與 worker 的費用在兩種主核下完全相同。2026-11-10（5.6 尚未發表）的三項任務對照中，Opus 5.5 每項任務的費用都低於 Fable 5.2，而 Fable 5.2 比 Fable 5.1 快 8% 到 32%（各 n=3，樣本很小）。
- **任務時間。** Fable 的單一回合較長：在 `high` effort 下，一個需要蒐集情境、實作並自我驗證的請求常跑數分鐘，困難任務單一回合跑到 15 分鐘屬於正常現象。Opus 5.6 與 5.5 都預設 `medium`，Opus 5.5 在這個等級就能以更少步驟與約一半的 token 達到或超過 Opus 5 的 `high`。兩者在 `xhigh` / `max` 都會明顯變慢。effort 是兩種模型共同的時間與費用主要控制桿：session 內用 `/effort`，或設定 `~/.claude/settings.json` 的 `effortLevel`，或環境變數 `CLAUDE_CODE_EFFORT_LEVEL`。
- **能力。** Fable 在長程自主執行、需要主核自行釐清的模糊需求、牽涉隱含不變量的跨模組重構、深度程式碼審查，以及長時間協調平行子代理這些工作上領先；它的 `low` / `medium` 仍然很強，常超過前代模型的 `xhigh`。Opus 在規格明確的多步驟 agentic 開發與審查上性價比更好：不只每 token 便宜，每個解完的任務也更便宜。
- **錢花在哪裡。** 帳單由主核的快取讀取與輸出主導。下方兩場 session（2026-10-19 至 2026-10-22 於 Fable 5.1 量測）中主核占總費用 70% 到 85%，2026-10-19 至 2026-10-22 的 session 整體約 90%。未釘定的子代理會繼承主核模型：內建的 `general-purpose` 代理與帶明確 `model` 的未指定型別 `Agent` 呼叫，hook 刻意不動它們（內建 `Explore` 自 2.8.0 起預設釘定，詳見 README）；實測中一個繼承 `fable` 的子代理，費用約為十三個 `haiku` scout 的 40 倍。

### 真實使用的樣子（2026-10-23 至 2026-11-02）

一台機器，互動式 Claude Code，`mitosis-cost-report.py --fleet`，Fable 5.1 牌價：40 個 session、5,799 次主核工具呼叫、27 次 `Agent` 呼叫（0.5%），Bash 占工具呼叫的 77%。主核約 492 美元，子代理約 11.4 美元（2.3%）。子代理支出中 23.8% 未釘定（2 次 `Explore` 呼叫，2.71 美元），沒有任何子代理跑在 haiku。這樣的使用下外掛幾乎沒有委派。限制是單一使用者、單一機器、11 天與牌價；這不代表較常委派的使用者會看到同樣結果。

較早的量測，2026-10-19 至 2026-10-22（Fable 5.1）：主核約占 90% 費用；報表的全主核反事實低約 5.3%，大量委派的 session 低 15% 到 17%。這是重新計價，不是節省，而且下方的對照實驗並未重現成本上的好處。

### 建議

| 情境 | 主核 | Effort |
| :--- | :--- | :--- |
| 日常編排、規格明確的任務（預設） | `opus` | `medium`；架構為主的回合用 `high` |
| 對成本敏感的大量例行任務 | `opus` | `low` / `medium` |
| 數小時無人看管的自主長跑 | `fable` | `medium`；只有最難的部分用 `high` |
| 需求模糊，需要主核自行釐清 | `fable` | `medium` |
| 牽涉不變量、並行或安全性的跨模組重構 | `fable` | `high` |
| 大型 diff 的深度審查或 repo 歷史追查 | `fable` | `medium` |

外掛在 Claude Code 上的預設釘定目標是 `opus`，理由相同。舊的經驗法則（主核占三分之二以上 token 就代表浪費主核價格）已撤回：數據不支持。在 11 天的量測中，主核承擔幾乎全部費用，因為大部分工作是主核上的 Bash，`Agent` 呼叫只占工具呼叫的 0.5%。數據支持的結論比較窄：用 `--fleet` 檢查有沒有未釘定的子代理（上述占子代理支出的 23.8%），以及子代理是否從未跑在 `haiku`，先修這些，再考慮換模型。

**示例試算**（純假設，非實測）：主核每個任務讀 300K 輸入 token（80% 來自快取）、寫 30K 輸出 token。

| 主核 | 輸入（60K） | 快取讀取（240K） | 輸出（30K） | 每任務 |
| :--- | ---: | ---: | ---: | ---: |
| `fable`（5.2） | 0.48 | 0.05 | 1.20 | 約 1.73 美元 |
| `opus` | 0.24 | 0.05 | 0.60 | 約 0.89 美元 |

光主核就差約 2 倍，scout 與 worker 的費用兩列相同。真實 session 的回合數與 effort 都不同，請自行量測。

**快速模式（fast mode）。** 支援的模型（`claude-fable-5-2`、`claude-mythos-5-2`、平台有提供時的 `claude-opus-5-6`、`claude-opus-5-5`、`claude-opus-5`、`claude-opus-4-8`）在快速模式下，每一類 token 都以標準價的 2 倍計費，包含快取讀取與寫入。Claude Code 的對話紀錄以 `usage.speed = "fast"` 標記這類回合；成本報表會讀取這個欄位，以 2 倍計價，並另印一行 `fast mode:` 列出這些回合的 token 與美元（已含在總計內）。

**訂閱方案（Pro / Max）。** 訂閱不按 token 計費，但用量上限同樣依模型階層加權，方向一致，所以 `fable` 主核消耗上限的速度明顯快於 `opus`。上述判斷原則不變；下方報表仍能告訴你是哪個模型在吃額度。

### agy（Gemini）主核

量測日期 2026-11-19（agy 1.5.11，7 項循序任務各跑 3 次，未載入外掛；成本為 agy 回報的 token 乘以牌價，屬 token 等值）。API 牌價（每百萬 token）：

| 模型 | 輸入 | 快取讀取 | 輸出（含思考） | 免費額度 |
| :--- | ---: | ---: | ---: | :--- |
| Gemini 4 Neon | 3.00 | 0.15 | 15.00 | 無 |
| Gemini 4 Hydrogen | 1.50 | 0.075 | 7.50 | 有 |
| Gemini Helium（原廠公布） | 1.50 | 不適用 | 7.50 | 不適用 |
| Gemini 4 Carbon | 2.00（12/1 起 4.00） | 0.10（12/1 起 0.20） | 10.00（12/1 起 20.00） | 不適用 |

Gemini Helium（2.10.0）牌價與 Hydrogen 相同（1.50 / 7.50），原廠表示預設思考等級下輸出 token 少 40% 以上。比較結果：見發行說明（Comparison results: see release notes.）。詳見 [README](../README.zh-TW.md)。

Neon High 花費 US$7.85（21/21），Hydrogen High 為 US$2.10（21/21），約 3.7 倍，但牌價只差 2 倍。原因在隱含快取：Hydrogen 的輸入有 83.4% 命中快取，Neon High 只有 46.0%；在最長的日誌診斷任務 03 上為 89% 對 39%，其中一次 Neon 執行曾連續 7 步 cache_read=0，輸入從 47K 增至 89K（並非壓縮對話）。短任務兩者都約 60%。代理迴圈每一步都會重送不斷變長的上下文，命中率較低就會把 2 倍牌價再放大。XHigh（US$22.24、命中率 15.7%、19/21）與 Orchestrator (Neon)（US$21.75、命中率 26.9%、20/21）在循序工作上的花費約為 Neon High 的 3 倍。限制：每格 n=3，快取命中率可能反映上市首日的伺服器狀態。詳見 [README](../README.zh-TW.md) 與 [cyberq.tw 文章](https://cyberq.tw/2026/11/19/real-world-testing-with-gemini-4-neon/)。

### 實際量測：`scripts/mitosis-cost-report.py`

只用標準函式庫的腳本，讀取 Claude Code transcript（`~/.claude/projects/<專案>/<session>.jsonl` 與 `<session>/subagents/agent-*.jsonl`），依訊息 id 去除串流重複的用量記錄，按模型彙總 token，區分主核與子代理，並以內建價目表估算美元（`--prices file.json` 可覆寫）。快取寫入對主核採 1 小時費率、對子代理採 5 分鐘費率（`--primary-cache-ttl` / `--subagent-cache-ttl`），在已驗證的 session 上能精確重現 Claude Code 自己的費用數字（`claude -p --output-format json`）：

```bash
python3 scripts/mitosis-cost-report.py                     # 目前專案最新的 session
python3 scripts/mitosis-cost-report.py --last 2            # 最新兩個 session 並排比較
python3 scripts/mitosis-cost-report.py --session <id-A> --session <id-B> --json
python3 scripts/mitosis-cost-report.py --fleet --since 2026-10-23 --until 2026-11-02 --entrypoint cli   # 委派率、每個子代理的模型、未釘定支出
python3 scripts/mitosis-cost-report.py --format ccusage    # 格式同 `ccusage session --json`（ccusage 20.x）
python3 scripts/mitosis-cost-report.py --debug-log /tmp/mitosis-orchestrator/<session>/mitosis_orchestrator_debug.log
```

1.7.0 起報表多一行反事實金額：把每筆子代理列改用主核模型重新計價（全尖端模型的反事實），再與實際釘定的偵察者與執行者費用比較。`--format text|json|ccusage` 選擇輸出格式（`--json` 仍是別名）。若存在 hook 除錯日誌（`*_MITOSIS_DEBUG=1`，自動依 session 尋找，或用 `--debug-log` 指定），報表會多一段路由統計，列出各階層的決策數與觸發的規則。

兩場真實（但不同）任務的節錄輸出，各用一種主核（於 Fable 5.1 上量測，當時尚無 5.2）：

```text
  model                 role        turns      input    cache_w     cache_r    output  thinking       USD
  claude-fable-5-1      primary        60      1,740    252,164  10,664,346    99,292    22,559    12.691
  claude-fable-5-1      subagent       17        514    127,169   1,449,838     4,974       241     2.206
  claude-haiku-5-5      subagent       13         26    171,781   1,520,729    27,748    18,087     0.051
  TOTAL USD 14.948   primary share: 77% of tokens, 85% of USD

Comparison
  session       primary model(s)                    duration  primary USD  subagent USD  total USD
  e93f5d3f-0a4  claude-fable-5-1                    1h19m02s       12.691         2.256     14.948
  25dcc449-ba9  claude-opus-5-5                       58m29s        8.153         3.467     11.620
```

下結論前請用同一個任務分別跑兩種主核；上面兩場是不同的工作。其中 `claude-fable-5-1 subagent` 那一列就是前述的繼承模型陷阱。

`--fleet`（2.4.0）讀取時間範圍內所有 session，回報 `Agent` 呼叫占工具呼叫的比例、每個子代理實際使用的模型，以及未釘定的子代理支出。`--entrypoint` 依 session 的啟動方式篩選。2.4.0 也修正了專案目錄編碼：含底線的工作目錄在預設模式下會失敗。

### 明確 `/orchestrate` 值得嗎？（對照實驗）

事先登記於 `evals/compare/PROTOCOL.md`，在任何計分執行前以雜湊封存。三種任務（查詢、六個成因的修正、當作對照組的 21 步循序維運作業）乘以兩個組別（外掛關閉；外掛開啟並使用 `/mitosis-orchestrator:orchestrate`）乘以三次重複，共 18 次計分，相同模型與旗標，預算 60 美元。每種任務依成功數與成本的固定規則判為 BENEFIT、HARM 或 INCONCLUSIVE。

範圍：短任務，主核尖峰情境為 39K 至 86K token。此判定對長 session 不置一詞，這裡的 INCONCLUSIVE 或 HARM 也不是反對在長 session 使用外掛的證據。

結果（Claude Code，`opus` `medium`，18 次計分，全部成功，沒有觸頂、逾時或疑似洩漏；含 2 次暖機共 14.13 美元）。外掛 commit 為 `afefb43`。詳見 `evals/compare/RESULTS.md`。

| 任務 | 關閉組中位數（美元） | 開啟組中位數（美元） | 差異 | 判定 |
| :--- | ---: | ---: | :--- | :--- |
| lookup | 0.6117 | 0.9694 | 開啟組高 58% | HARM |
| ops | 0.4367 | 0.4857 | 開啟組高 11% | HARM |
| fix | 0.8240 | 0.8159 | 開啟組低 1% | INCONCLUSIVE |

1. 判定依照封存的規則。依事先登記的行動，技能現在說明何時不該使用，2.5 也不投資在委派率上。
2. 它量到什麼：開啟組 9 次中有 7 次即使明確使用 `/orchestrate` 也沒有派出任何子代理，子代理成本一次為 0.05 美元、另一次為 0.35 美元，所以額外成本不是子代理造成的。本項先前曾推論額外成本「多半來自載入技能與 hook 情境」，那是由 `Agent` 次數與主核成本推出的，並非量測。2.5 的額外開銷實驗（`evals/overhead/RESULTS.md`，摘要見 README）量測了這件事，依其封存公式只解釋約四分之一，輸出 token 約占 45%（2026-11-04 更正，見該檔）。
3. 限制：每組 n=3、3 次未校正的比較，ops 只是剛好越過 10% 線，絕對差距約 0.05 美元。任務很短（尖峰情境 40K 至 90K，真實 session 的中位數為 274K），所以對長 session 與情境保護不置一詞。
4. 第一次嘗試在一次計分後停止，因為防竄改檢查把 hook 寫出的位元組碼當成變更。測試工具修正並重新封存；那次執行（成功，0.70 美元，關閉組）被捨棄，沒有重用。

這些結果不支持任何「此外掛省錢」的說法。真正可平行的工作其平行效益，這裡沒有量測。長工作階段每組校準一輪（`evals/long/RESULTS.md`，不是判定）：主核情境成長少 30%，總成本高 71%。

### 調整子細胞

自 1.3.2 起，Claude Code 的 hook 在改寫 `Agent` 呼叫時會同時釘定 `effort` 與 `model`：scout 用 `low`、worker 用 `medium`（與 Codex 角色相同）。呼叫端若已帶合法的 `effort` 則予以尊重。可依階層覆寫或整個關閉：

```bash
export CLAUDE_MITOSIS_WORKER_MODEL=opus      # fable 主核搭配較強的 worker（haiku|sonnet|opus|fable）
export CLAUDE_MITOSIS_SCOUT_EFFORT=medium    # low|medium|high|xhigh|max
export CLAUDE_MITOSIS_PIN_EFFORT=0           # 不再加 effort；模型仍會釘定
```
