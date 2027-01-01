# Mitosis Orchestrator (`mitosis-orchestrator`)

[![CI](https://github.com/ivanusto/mitosis-orchestrator/actions/workflows/ci.yml/badge.svg)](https://github.com/ivanusto/mitosis-orchestrator/actions/workflows/ci.yml)

<p align="center">
  <img src="./assets/hero.png" width="100%" alt="Mitosis Orchestrator：尖端模型主核負責規劃，子細胞負責查找與修改，由 hook 強制分工" />
</p>

<p align="center">
  <strong>跨模型有絲分裂編排外掛，支援三大 AI CLI 平台</strong><br/>
  <em>Google Antigravity (<code>agy</code>) · Anthropic Claude Code · OpenAI Codex CLI</em><br/>
  <a href="./README.md">English Documentation (README.md)</a> · <a href="./CHANGELOG.md">版本紀錄 (Changelog)</a> · <a href="./SECURITY.md">安全性 (Security)</a> · <a href="./CONTRIBUTING.md">貢獻指南 (Contributing)</a> · <a href="./rules/AGENTS.md">編排規則 (Rules)</a>
</p>

> **2.8.0 新功能：內建 Explore 子代理費用省下約四成（39%）。** Claude Code 內建的 `Explore` 原本會繼承主核模型（opus），現在改依提示詞釘定：單純查詢走 haiku，研究與分析走 sonnet。把一台機器 2026-10-19 至 2026-11-29 的 19 次真實 Explore 呼叫套用牌價，opus 為 16.60 美元，sonnet 為 10.18 美元。token 數不變；省下的比例低於 sonnet 的半價，是因為這些 token 有 91% 是快取讀取，而兩個模型的快取讀取同價。這只是 Explore 的部分：一般帳單中主核占八到九成，整體帳單降幅會小得多。這是用真實用量重新計價的試算，不是對照實驗。細節見[外掛是否真的生效？](#外掛是否真的生效240)與 [2.8.0 版本紀錄](./CHANGELOG.md)。

<p align="center">
  <img src="./assets/explore-cost-zh.png" width="100%" alt="19 次真實 Explore 呼叫套用牌價：opus 16.60 美元，2.8.0 分層釘定改用 sonnet 後 10.18 美元，省 39%；兩者的快取讀取同價" />
</p>

---

## 專案簡介：為什麼命名為 Mitosis（有絲分裂）？

靈感源自生物學的**細胞有絲分裂（Mitosis）**。**Mitosis Orchestrator** 將您選用的**尖端推理模型（Frontier Model）**定位為系統的**主核架構師（Master Nucleus）**。主核不再把上下文視窗填滿單檔搜尋、原始 Log 翻找或反覆的「修改後再跑測試」迴圈，而是將複雜的工程任務有紀律地「分裂」並平行委派給兩類專職子細胞（Subagents）：

- **主核架構師（Primary Frontier Orchestrator）**：專注於高階架構設計、API 介面契約、跨模組重構決策、資安與並行性把關，以及最終結果的統合驗證。
- **執行子代理（`flash-worker` · `worker`）**：負責跨檔案程式碼探索、呼叫圖（Call-Graph）追蹤、外部文件查證、撰寫與執行測試，以及在明確允許清單內的局部修改。
- **偵察子代理（`flash-lite-scout` · `explorer`）**：負責高併發、低延遲的唯讀單跳偵察：快速定位檔案與符號、執行 `grep`/`glob` 搜尋、切片檢視 `.log` 與 `transcript.jsonl`，以及單一檔案結構摘要。agy 1.5 起偵察子代理只有 `read_file`，只能讀主代理指名的路徑；搜尋、列目錄與 git 檢查改派 `flash-worker`。

**用途。** 把主核的情境與雜訊式的讀取隔開，以及對真正可平行的工作做平行處理。這兩點都沒有在下方的對照實驗中量測；我們唯一做過的成本比較沒有發現節省（見[外掛是否真的生效？](#外掛是否真的生效240)）。上方 2.8.0 的 Explore 數字範圍較窄：只是把一種子代理從主核模型移開。

## 實際畫面

在小型示範專案上以 Claude Code（主核 Opus 5.5）實際執行 `/orchestrate`。主核先派 `flash-lite-scout` 找出函式位置，再派 `flash-worker` 撰寫並執行測試，最後自己複查結果：

<p align="center"><img src="./assets/screenshots/orchestrate-zh.png" width="820" alt="Claude Code 工作階段：主核派出 flash-lite-scout 與 flash-worker，再自行驗證測試" /></p>

同一場工作階段的 `scripts/mitosis-cost-report.py` 報表：scout 跑在 haiku、worker 跑在 sonnet，費用大部分仍來自主核（編排並未讓這次執行變便宜，見下方對照實驗；見 [Claude Code 主核模型選擇](./docs/cost.zh-TW.md#claude-code-主核模型選擇fable-52-與-opus-56)）：

<p align="center"><img src="./assets/screenshots/cost.png" width="820" alt="費用報表：haiku 偵察者、sonnet 執行者、opus 主核，合計 0.41 美元" /></p>

路由評測（`python3 tests/test_routing_eval.py`）：所有標註資料集都沒有把執行者的任務送給唯讀的偵察者（見[路由評測](#路由評測)）：

<p align="center"><img src="./assets/screenshots/eval.png" width="720" alt="訓練集與 v1 到 v5 盲測集的路由混淆矩陣" /></p>

---


## 快速開始

選你使用的 CLI。每一段都有安裝指令，以及一行更新指令。

**Claude Code**

```bash
# 安裝
claude plugin marketplace add ivanusto/mitosis-orchestrator
claude plugin install mitosis-orchestrator@mitosis-orchestrator

# 更新（完成後開新 session）
claude plugin marketplace update mitosis-orchestrator && claude plugin update mitosis-orchestrator@mitosis-orchestrator
```

**OpenAI Codex CLI**

```bash
# 安裝
git clone https://github.com/ivanusto/mitosis-orchestrator.git ~/mitosis-orchestrator
python3 ~/mitosis-orchestrator/scripts/setup-codex.py
codex plugin marketplace add ~/mitosis-orchestrator
codex plugin add mitosis-orchestrator@mitosis-orchestrator
# 接著在 ~/.codex/config.toml 的 [features] 設 hooks = true，開啟 Codex 並在 /hooks 核准外掛 hook

# 更新（重新 add 會刷新外掛快照）。每次更新都需要 hook review：請開一次 Codex 並接受。
# 接受前 `codex exec` 只會顯示 `hook: ... Failed`，工作照常繼續但沒有守衛，即使 hooks 檔沒有變動也一樣
git -C ~/mitosis-orchestrator pull && python3 ~/mitosis-orchestrator/scripts/setup-codex.py && codex plugin add mitosis-orchestrator@mitosis-orchestrator
```

**Google Antigravity（`agy`）**

```bash
# 安裝（agy 會自動載入外掛目錄下的每個子目錄）
git clone https://github.com/ivanusto/mitosis-orchestrator.git ~/.gemini/config/plugins/mitosis-orchestrator

# 更新
git -C ~/.gemini/config/plugins/mitosis-orchestrator pull
```

確認是否生效：開新 session 會出現 `[Mitosis Orchestrator Active] ...` 橫幅，指令清單裡有 `/orchestrate`。完整選項、需求與各安裝腳本會改動的內容，請見[安裝與設定方式](#安裝與設定方式)。

---

## 支援的主核尖端模型清單

Mitosis Orchestrator 在三大平台都支援尖端推理模型擔任主核，並透過邊界正規表示式攔截輕量模型擔任主代理：

| 模型廠商 | 支援作為主代理的尖端模型 (Primary Orchestrator) | 自動攔截的輕量級模型 (Small-Tier Filter) |
| :--- | :--- | :--- |
| **OpenAI** (Codex CLI / API) | **`gpt-6.3-astra`**、`gpt-6.2-sol`、`gpt-6.2-astra`、`gpt-6.1-sol`、**`gpt-5.6-sol`**、`gpt-5.6-terra`、`gpt-6.1-terra`、`gpt-6-astra`、`o1`、`o3`、`o4` | `gpt-5.6-luna`、`gpt-6-luna`、`gpt-5.4-mini`、`o4-mini`、`o3-mini`、`gpt-4.1-mini` |
| **Anthropic** (Claude Code) | **`fable`**（Claude Fable 5.2）、**`opus`**（Claude Opus 5.6）、`sonnet`（Claude Sonnet 5.6） | `haiku`（Claude Haiku 5.5、`claude-haiku-*`） |
| **Google Gemini** (Antigravity `agy`) | `Gemini Helium (Medium / High / XHigh)`（agy 1.6.1 以上）、`Gemini 4 Hydrogen (High / XHigh)`（預設 High）、`Gemini 4 Carbon (High / Medium)`（agy 1.5.5 以上，僅限 ADC 登入）、`Gemini 4 Neon (Low / Medium / High / XHigh)`（agy 1.5.11 以上）、`Gemini 4 Argon (High / Medium)`（仍可辨識；agy 1.5.30 的 `agy models` 已不再列出）、`Orchestrator (Neon / Carbon / Argon)`（agy 1.5.7 以上）、`Gemini Pro`、`Gemini Ultra` | `gemini-3-flash`、`gemini-flash-lite`、`gemini-nano`、`Gemini Helium (Low)`、`Gemini 4 Hydrogen (Low / Medium)` |
| **xAI** | `Grok 3`、`Grok 4`、`grok-3`、`grok-4`、`grok-3-thinking` | `grok-3-mini`、`grok-3-mini-fast` |
| **DeepSeek** | `DeepSeek-R1`、`DeepSeek-V3`、`deepseek-reasoner`、`deepseek-chat` | `deepseek-lite` |
| **Alibaba Qwen** | `Qwen Max`、`Qwen Plus`、`Qwen 2.5 / 3`、`QwQ`（`qwq-32b`） | `qwen-lite`、`qwen-vl-lite` |

> agy 的預設綁定目標與建議值改為 `Gemini 4 Hydrogen (High)`（原為 Argon）。Gemini 4 Neon 與 Carbon 相同，任何等級（Low、Medium、High、XHigh）都視為尖端模型；Orchestrator (Neon)（`gemini-pro-orchestrator-neon`）由 Neon 規劃，再交給內部執行者。`Orchestrator (Neon)`、`Orchestrator (Carbon)` 與 `Orchestrator (Argon)`（agy 1.5.7 以上）本身已在內部分工：由 Neon、Carbon 或 Argon 負責規劃，Hydrogen 負責執行。本外掛的子代理派工（`flash-worker` / `flash-lite-scout`）是疊加在其上。Gemini 4 Hydrogen 只有 High、XHigh（Extra High）或未指定等級時才視為尖端模型，Low 與 Medium 視為小型模型。Orchestrator (Carbon) 在規劃結束（`exit_plan_mode`）後交給內部執行者，hook 收到的 `modelName` 會變成 `gemini-flash-worker-agy`，本外掛視為 Orchestrator 的一部分，不發非尖端警告。

> [!NOTE]
> 內建邊界過濾器（`(?<![a-z0-9])(flash|lite|mini|nano|haiku|luna|spark)(?![a-z0-9])`）排除 `mini`、`flash`、`lite`、`haiku`、`nano`、`luna`、`spark` 輕量模型，同時確保 `gemini` 不會誤判。

---

## Claude Code 主核模型選擇：Fable 5.2 與 Opus 5.6

- 建議預設：`opus` 搭配 `medium` effort；scout（`haiku`）與 worker（`sonnet`）由 hook 釘定。
- 數小時自主長跑、需求模糊、牽涉隱含不變量的跨模組重構與深度審查，改用 `fable`。
- 自 Claude Code 2.1.354 起，多數方案的 `opus` 與 `sonnet` 別名會解析為 Opus 5.6 與 Sonnet 5.6（Enterprise 需由管理員先開啟）。價格與 5.5 相同，釘定設定不必更改。
- Fable 5.2 的價格是 Opus 5.6 的 2 倍（每百萬 token 為 8／40 對 4／20，1 小時快取寫入為 16 對 8）。2026-11-10（5.6 尚未發表）的三項任務對照中，Opus 5.5 每項任務都比 Fable 5.2 便宜，而 Fable 5.2 比 Fable 5.1 快 8% 到 32%（各 n=3，樣本很小）。
- 快速模式對每一類 token 以 2 倍計費；`mitosis-cost-report.py` 會讀取對話紀錄的 `usage.speed` 並據以計價。
- 在 Fable 5.1 上量測的 session 中，主核占總費用 70% 到 85%，因此主核模型與 effort 是最大的成本控制桿。
- 價格、示例試算、成本報表與子細胞調整，見 [docs/cost.zh-TW.md](./docs/cost.zh-TW.md)。

---

## agy 主核怎麼選：Neon、Hydrogen、XHigh 與 Orchestrator

數據來自 [cyberq.tw 2026-11-19 的實測文章](https://cyberq.tw/2026/11/19/real-world-testing-with-gemini-4-neon/)：agy 1.5.11 無頭模式，以 bwrap 隔離檔案系統，每次執行重建全新的 `AGY_HOME`，harness-bench 7 項循序單一目錄任務，各跑 3 次，上限 900 秒，未載入任何使用者外掛。成本為 agy 回報的 token 乘以 API 標準牌價，屬 token 等值，並非實際帳單。

| 組別 | 通過 | 總耗時 | Token | Token 等值成本 | 快取命中率 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Neon High | 21/21 | 1,923.6 秒 | 4.09M | US$7.85 | 46.0% |
| Neon XHigh | 19/21 | 4,313.0 秒 | 7.98M | US$22.24 | 15.7% |
| Orchestrator (Neon) | 20/21 | 3,649.2 秒 | 9.10M | US$21.75 | 26.9% |
| Hydrogen High | 21/21 | 1,421.3 秒 | 5.13M | US$2.10 | 83.4% |

- 排除耗時最長的日誌診斷任務 03 之後，各任務中位數加總為：Hydrogen 160.7 秒、Neon High 290.0 秒（1.8 倍）、Orchestrator 370.3 秒、XHigh 607.1 秒；成本為 Neon High US$1.88 對 Hydrogen US$0.82。
- 任務 03 的隱含快取命中率為 Neon High 39% 對 Hydrogen 89%（其中一次 Neon 執行曾連續 7 步 cache_read=0，輸入從 47K 增至 89K，並非壓縮對話所致）；短任務兩者都約 60%。
- API 牌價（每百萬 token，輸入／快取讀取／輸出含思考）：Neon 3.00／0.15／15.00；Hydrogen 1.50／0.075／7.50；Carbon 在 11/30 前為 2.00／0.10／10.00，12/1 起為 4.00／0.20／20.00。Neon 沒有免費額度，Hydrogen 有。

建議：

- 使用 API 金鑰者：以 Hydrogen High 作為主核，遇到困難的問題診斷或重構時改用 Neon High。
- Pro／Ultra 訂閱使用者：使用 Neon High。
- 循序、單執行緒的寫程式工作，不要預設使用 XHigh 或 Orchestrator。Orchestrator 本身已在內部分工，外掛派工會疊加其上。自 2.7.8 起，外掛會為此加上一行提示（`AGY_MITOSIS_PRIMARY_ADVICE=0` 可關閉）。

自 agy 1.5.20 起，`agy models` 也列出 Claude Opus 5.5 與 Sonnet 5.5，本外掛在 agy 上視為尖端主核接受（`gpt-oss-120b` 會警告）。

限制：每格 n=3、單一作者、成本為 token 等值、快取命中率可能反映上市首日的伺服器狀態、Carbon 未在相同條件下量測，且這些執行並未載入本外掛。

---

## 安裝與設定方式

需求：Python 3.11 以上（只用標準函式庫；Codex 安裝腳本用到 `tomllib`）、`git`。

**Windows。** agy 透過 `cmd /c` 執行 hook，並依序嘗試 `python3`、`python`、`py -3`，一般安裝方式都能用。`%LOCALAPPDATA%\Microsoft\WindowsApps` 裡的 Microsoft Store 別名不會執行任何東西，只回傳 9009，後備鏈會跳過它們。如果有壞掉的 `python` 遮住真正的 Python，請修正 `PATH`，或到「設定 > 應用程式 > 進階應用程式設定 > 應用程式執行別名」關閉別名。**完全沒有可用的 Python 時，hook 不輸出任何內容並以 0 結束：** CLI 照常運作（在 agy 上 hook 失敗會擋下所有工具），但路由、模型釘定與守衛都會失效，而且不會有任何警告。可用 `python3 --version`、`python --version` 或 `py -3 --version` 確認。

<!-- BEGIN GENERATED: compat -->
### 已驗證的 CLI 版本

下表是本外掛版本實際驗證過的 CLI 版本。你的 CLI 較新只表示尚未驗證，不代表壞掉；`mitosis-doctor` 會以資訊列 `<platform>.cli_verified` 顯示，且不影響結束碼。

| 平台 | 已驗證版本 | 驗證日期 | 方式 |
| --- | --- | --- | --- |
| Claude Code | 2.1.358 | 2027-01-01 | 以 opus（Opus 5.6）為主核，在 auto mode 下做 headless 實跑：內建 Explore、flash-lite-scout 與 flash-worker，另用發行版程式碼跑一次 Workflow（一個代理有指定模型、一個沒有） |
| Codex CLI | 0.180.0 | 2027-01-01 | 隔離的 CODEX_HOME 安裝分支版外掛，並在 TUI 中信任 hook：以 gpt-6.3-astra（medium）為主核，透過 `codex exec -s workspace-write` 派出 explorer 與 worker，另跑一次需要核准的指令，並以 hook 信任雜湊 oracle 對 0.180.0 的 app-server 比對（2026-12-23）。2.11.0 的程式碼另在隔離環境以 `--dangerously-bypass-hook-trust` 重跑 explorer 與 worker（2027-01-01） |
| agy | 1.6.7 | 2027-01-01 | 在隔離的 HOME 中，以 gemini-4-hydrogen-high 為主核做 headless 實跑：/orchestrate（一次失敗的指令、並行指令、一個偵察子代理、一個執行子代理）、一個 Helium（Medium）worker，以及用發行版程式碼跑 run_workflow（ScriptPath 有指定模型與沒指定各一次） |

- Claude Code：自 2.1.354 起，多數方案的 `opus` 與 `sonnet` 解析為 Opus 5.6 與 Sonnet 5.6：實跑中主核為 `claude-opus-5-6`、worker 為 `claude-sonnet-5-6`、scout 與 Explore 查找為 `claude-haiku-5-5`，`pin_verified` 皆成立。以 `SubagentHandback` 交出的報告先在 PreToolUse 檢查，並與 SubagentStop 共用每個子代理一次的重寫機會：995 字元的報告被退件一次，297 字元的重交通過。這段退件流程在 2.1.357 測過，這次沒有重跑。`Workflow` 中沒寫 `model` 的代理以主核模型執行，hook 的提示有送達主核，且沒有回傳任何權限決定。與 2.1.357 相比，必要的 payload 鍵沒有變動。
- Codex CLI：payload 形狀與 hook 信任雜湊算法都與 0.179.0 相同。explorer 實際跑 `gpt-6-luna`、worker 跑 `gpt-6.1-terra`，兩者 `pin_verified` 皆成立、報告合格，所有 hook 都是 Completed。0.180 在符合條件的 `workspace-write` 工作階段，預設把核准交給自動審核。審核者是內部的 `codex-auto-review` 代理：它沒有觸發本外掛的任何 hook，不計入子代理，也不會被釘定。隱藏的 `gpt-reserve`（需另行註冊）不判為尖端主核。
- agy：scout 實際跑 `gemini-3.5-flash-lite`、worker 跑 `gemini-4-hydrogen-tiered-high`，兩份報告都合格，原生 hooks.json（含 PreInvocation）照常載入。自 1.6.2 起，agy 會同時執行同一回合中可並行的工具呼叫：四個並行指令的 hook 交錯到達，斷路器仍正確計入兩次失敗。以 `agy plugin install` 安裝後直接啟用，互動式 `/plugin` 面板則會先列出 hook 供審核（1.6.2）。`run_workflow` 的代理屬於主代理，會以啟動者的 `rootConversationId` 觸發外掛 hook，自 2.11.0 起 hook 不再把它們當成主核。Gemini Helium worker 這次有重跑，實際模型為 `gemini-helium-medium`。id 為 `gemini-helium-{low,medium,high,xhigh}`（沒有「4」），代理定義檔的 `model` 會蓋過 `Model`，所以 Helium worker 改用產生的 `flash-worker-helium` 定義（不含 model 欄位）。
<!-- END GENERATED: compat -->

### 平台一：Google Antigravity (`agy` 1.4 以上)

```bash
git clone https://github.com/ivanusto/mitosis-orchestrator.git ~/mitosis-orchestrator
agy plugin install ~/mitosis-orchestrator
agy plugin list            # mitosis-orchestrator (enabled, 2.11.0)
```

也可以直接 clone 到全域外掛目錄，`agy` 會自動載入該目錄下的每個外掛：

```bash
git clone https://github.com/ivanusto/mitosis-orchestrator.git ~/.gemini/config/plugins/mitosis-orchestrator
agy plugin validate ~/.gemini/config/plugins/mitosis-orchestrator --strict
```

> [!WARNING]
> 若裝著僅支援 agy 的姊妹外掛 [`just-agy-orchestrator`](https://github.com/ivanusto/just-agy-orchestrator)（原名 `argon-orchestrator`），請先移除或停用（`agy plugin uninstall just-agy-orchestrator`，舊安裝則為 `argon-orchestrator`）。兩者的 skill 都叫 `orchestrate`、agent 都叫 `flash-worker` / `flash-lite-scout`，同時啟用會互相衝突並跑兩套 hook。

### 平台二：Anthropic Claude Code (2.1.292 以上)

本 repo 本身就是單一外掛的 marketplace（`.claude-plugin/marketplace.json`），可直接從 GitHub 安裝：

```bash
claude plugin marketplace add ivanusto/mitosis-orchestrator
claude plugin install mitosis-orchestrator@mitosis-orchestrator
claude plugin list         # mitosis-orchestrator@mitosis-orchestrator  ✔ enabled
```

之後更新：`claude plugin marketplace update mitosis-orchestrator && claude plugin update mitosis-orchestrator@mitosis-orchestrator`。

本機開發時改用本機路徑當 marketplace（`claude plugin marketplace add /path/to/mitosis-orchestrator`），或只在單次 session 載入：

```bash
claude --plugin-dir /path/to/mitosis-orchestrator
```

載入內容：`hooks/claude-hooks.json`（由 `.claude-plugin/plugin.json` 的 `hooks` 宣告）（SessionStart / UserPromptSubmit / PreToolUse / PostToolUse / SubagentStop / Stop）、`/orchestrate` skill，以及兩個可由 `Agent` 工具呼叫的子代理：`subagent_type: "mitosis-orchestrator:flash-lite-scout"`（haiku，effort `low`）與 `subagent_type: "mitosis-orchestrator:flash-worker"`（sonnet，effort `medium`）。驗證方式：開新 session 後應看到 `[Mitosis Orchestrator Active] Primary model is 'fable'.` 橫幅，且 `/orchestrate` 出現在指令清單。

### 平台三：OpenAI Codex CLI (0.134 以上；已驗證版本見上方表格)

```bash
git clone https://github.com/ivanusto/mitosis-orchestrator.git ~/mitosis-orchestrator
python3 ~/mitosis-orchestrator/scripts/setup-codex.py
codex exec --profile mitosis-scout "Locate where parse_token is defined"
```

安裝腳本可重複執行，依序完成：

1. **自動備份**：將 `$CODEX_HOME/config.toml` 複製為 `config.toml.bak`（`$CODEX_HOME` 預設 `~/.codex`）。
2. **同步規則**：將 `rules/AGENTS.md` 複製至 `$CODEX_HOME/AGENTS.md`。
3. **安裝角色**：將角色檔安裝至 `$CODEX_HOME/agents/`：`explorer.toml` 與 `flash-lite-scout.toml`（`gpt-6-luna`、`low`）、`worker.toml` 與 `flash-worker.toml`（`gpt-6.1-terra`、`medium`）。主代理可透過 `spawn_agent(agent_type=...)` 選用；`flash-*` 角色檔只有執行過這個安裝腳本後才存在。
4. **安裝 profile**：將 `mitosis-scout.config.toml` 與 `mitosis-worker.config.toml` 複製至 `$CODEX_HOME/`（Codex 0.134 起 `--profile <name>` 讀取 `$CODEX_HOME/<name>.config.toml`，舊的 `[profiles.*]` 區段已不再生效）。
5. **注入 MCP**：在 `config.toml` 寫入 `[mcp_servers.mitosis]`，使用執行安裝腳本的 Python 直譯器與 `scripts/mitosis-mcp-server.py` 的絕對路徑。
6. **完整性驗證**：校驗所有 TOML 並確認檔案存在。

MCP server 執行偵察子代理時使用 `--sandbox read-only`，執行子代理使用 `--sandbox workspace-write`；只有設定 `MITOSIS_CODEX_YOLO=1` 才會改用 `--dangerously-bypass-approvals-and-sandbox`。

1.7.0 起，外掛 hook 會把 `spawn_agent` 呼叫改寫為 Codex 內建的 `explorer`（偵察者）與 `worker` 角色，因為 Codex 0.163 會拒絕未知的 `agent_type`（`unknown agent_type '...'`），而 `flash-*` 角色在只安裝外掛時並不存在。模型與 effort 預設為 `gpt-6-luna` / `gpt-6.1-terra` 與 `low` / `medium`，可用 `CODEX_MITOSIS_SCOUT_MODEL`、`CODEX_MITOSIS_WORKER_MODEL`、`CODEX_MITOSIS_SCOUT_EFFORT`、`CODEX_MITOSIS_WORKER_EFFORT` 覆寫。這些值會經過驗證（模型會被嵌入 `codex exec -m` 指令），且沒有 `AGY_` 形式。`setup-codex.py` 會用生效後的值產生角色與 profile TOML，並透過 MCP 的 `env` 表傳給 MCP server。

**退回先前的模型。** 預設現在是 `gpt-6.1-terra`（執行）與 `gpt-6-luna`（偵察）。這兩者與先前那組之間，尚未量測過品質或成本的比較。要退回先前那組，請執行 `CODEX_MITOSIS_WORKER_MODEL=gpt-5.6-terra CODEX_MITOSIS_SCOUT_MODEL=gpt-5.6-luna python3 scripts/setup-codex.py`，並在 Codex 執行的環境中保持這兩個變數已匯出。否則 hook 會預期 6.x 模型，並對每個子代理回報釘定不符。

**最新模型與 `ultra` 等級（2.9.0，預設值於 2.10.0 變更）。** 自 2.10.0 起，Codex 預設主核改為 `gpt-6.3-astra`（GPT-6.3 Astra），因為 Codex 0.178 本身已把它設為未指定模型的新對話預設。它的成本較高：每百萬 token 牌價為輸入 8、快取輸入 0.40、輸出 40，是 `gpt-6.2-sol`（2 / 0.10 / 10）牌價的四倍。`gpt-6.2-sol` 仍受支援且較便宜，設定 `CODEX_MITOSIS_PRIMARY_MODEL=gpt-6.2-sol` 或 Codex 設定檔的 `model` 即可維持。它支援 low、medium、high、xhigh、max、ultra 等推理等級，另有新的 `persistent` 等級（24 小時時間預算，Codex 在 Bedrock 與 Vertex AI 上會隱藏；本次未測試，外掛也不會把子代理釘定在此等級：worker 與 scout 的推理等級覆寫仍只接受 low、medium、high、xhigh、max、minimal）。本外掛把它歸類為尖端模型，以它為主核時，explorer 被釘定為 `gpt-6-luna`。在 Codex 0.177.4 上以 `gpt-6.2-sol` 搭配 `ultra`（「最大推理並自動委派任務」）執行，主核在沒有被要求的情況下，經由 `spawn_agent` 自行派出 2 個 worker 與 1 個 explorer，三者都被本外掛釘定（`gpt-6.1-terra`、`gpt-6-luna`）。

**Gemini Helium（2.10.0）。** Google DeepMind 於 2026-12-19 發布 Gemini Helium。agy 1.6.1 的 id 為 `gemini-helium-low`、`gemini-helium-medium`、`gemini-helium-high`、`gemini-helium-xhigh`（顯示名稱如 `Gemini Helium (Low)`）。本外掛把 Medium、High、XHigh 與未帶等級的名稱視為尖端模型主核，不接受 Low。原廠公布的數字為每百萬 token 輸入 1.50 美元、輸出 7.50 美元，上下文 1M，預設思考等級即達到與 Hydrogen 相同的最高 Intelligence Index 分數，輸出 token 少 40% 以上，xhigh 為 55 分，Hydrogen 為 50 分（原廠數據，非本次實測）。agy 預設主核仍是 `Gemini 4 Hydrogen (High)`。worker 可設定 `AGY_MITOSIS_WORKER_MODEL`（見環境變數表），呼應 Google 建議由 Neon 規劃、Helium 以平行子代理執行。

**spawn 覆寫（2.9.0）。** 自 0.176 起，`spawn_agent` 接受 `model`、`reasoning_effort` 與 `fork_turns`（預設 `all`，或 `none`；僅在 `none` 時允許覆寫），並新增 `list_agent_models` 工具。實測：使用 `scripts/setup-codex.py` 安裝的角色檔時，以角色檔為準（主核要求 `gpt-6.2-sol`／`high`，實際得到 `gpt-6-luna`／`low`）。沒有角色檔（只裝外掛）時，子代理沿用主核的模型。2.9.0 只要 Codex 接受（主核自帶覆寫，或任何 `fork_turns` 為 `none` 的派工），就把釘定的模型與推理等級寫進派工參數，沒有角色檔也能釘定。完整歷史分叉不接受覆寫，仍要靠角色檔；角色檔不存在時，hook 訊息會說明子代理會沿用主核的模型，doctor 也會對缺少的角色檔回報 FAIL。

**Codex 上的 hook 為失效放行（fail-open）。** 每個 Codex hook 指令都以 `|| exit 0` 結尾，因此機器沒有 Python（或 hook 當掉）時，Codex 仍會執行工具，守衛會無聲失效。這是刻意的決定。Codex 的單一 hook `onFailure: block` 曾被評估但不採用，因為在沒有 Python 的機器上會擋下每一次工具呼叫。doctor 2.9 新增 `hooks.python` WARN 項目，讓這種情況看得見。

### 外掛 hook（Codex 0.128 以上）

Codex 也可以把 hook 當成外掛載入：

```bash
codex plugin marketplace add <path-to-repo>
codex plugin add mitosis-orchestrator@mitosis-orchestrator
```

請在 `config.toml` 啟用 hooks 功能，接著開啟 Codex，在 `/hooks` 核准外掛 hook；未核准的 hook 不會執行，工作階段仍會繼續，也就沒有守衛。**在 Codex 上，每次外掛更新都需要 review**，即使 hooks 檔沒有變動，因為 Codex 對整個外掛目錄計算雜湊（排除 `__pycache__`、`.venv`、`*.pyc` 與 `*.egg-info`）。更新後：執行 `python3 scripts/mitosis-doctor.py`（接受前會回報 `trust.bundle` FAIL，這是正確的），開啟 Codex 並接受 review，再執行一次 doctor（OK），並確認 `hook:` 行顯示 `Completed`。MCP server、agent 角色與 profile 仍需執行 `setup-codex.py`。

<p align="center"><img src="./assets/screenshots/codex-hook-review.jpg" width="560" alt="Codex 更新外掛後的畫面：Hooks need review，6 個 hook 為新增或已變更。選項：Review hooks、Trust all and continue、Continue without trusting（hook 不會執行）。" /><br/><em>每次更新外掛後，Codex 都會顯示這個畫面。在您信任這些 hook 之前，它們不會執行，守衛也不會生效。</em></p>

Codex 0.163（multi-agent v2）在 hook payload 裡把代理工具命名為 `collaboration<工具名>`（`collaborationspawn_agent`、`collaborationfollowup_task`、`collaborationsend_message`），而且 `message` 是加密字串。1.8.0 起 hook 會去掉 namespace 前綴，用 `task_name` 登記每個子代理（也就是 `followup_task` / `send_message` 的 `target`）；因為讀不到內容，送給偵察子代理的追加指令改為直接拒絕，不再逐字檢查。2.0 起，子代理自己的 hook（帶的是 `agent_id`，不是 `task_name`）會透過子代理 rollout 的第一行（`session_meta.agent_path`）綁定到對應紀錄，否則綁定到同角色中唯一尚未綁定的紀錄；`SubagentStop` 會更新該筆紀錄（stops、`last_turn_id`、`report_ok`）。2.1 起，若已綁定的偵察或執行子代理最後訊息不是四標頭回報（常見原因是尖端模型在讀不到的 `spawn_agent` 訊息裡自訂了標頭），會退回一次（`{"decision":"block"}`，Codex 讓子代理重答，第二次 `SubagentStop` 帶 `stop_hook_active: true`）。已於 Codex 0.163 驗證：`SubagentStop` 退回後，子代理會重新回答，主代理收到的是修正後的回報。代理定義檔註明四標頭優先於任務訊息，SessionStart 提示也會告訴主代理不要自訂回報標頭。在 Codex 執行環境設定 `CODEX_MITOSIS_DEBUG=1`，每次 hook 呼叫（原始工具名、輸入鍵、state）都會記到 `$TMPDIR/mitosis-orchestrator/<session>/mitosis_orchestrator_debug.log`。

---

## 核心組件與安全防護機制

### 1. 生命週期強制守衛 ([`hooks.json`](./hooks.json) · [`hooks/claude-hooks.json`](./hooks/claude-hooks.json) · [`scripts/enforce-orchestrator.py`](./scripts/enforce-orchestrator.py))
零外部依賴（僅 Python 3.8+ 標準函式庫；入口腳本加上 [`scripts/mitosis_hook/`](./scripts/mitosis_hook) 套件），每次呼叫約 30 毫秒，於每個代理生命週期運作。模型釘定與 scout 唯讀層是強制的；主核自己改檔與跑測試是否委派，預設只提醒（`*_MITOSIS_FASTPATH_MODE`）。Claude Code 端的 `PreToolUse` matcher 只涵蓋引擎真正檢查的工具（`Agent`、`Task`、`Bash`、`Read`、`NotebookRead`、`Write`、`Edit`、`NotebookEdit`、`SendMessage`、`SubagentHandback`、`Workflow`），`Grep` / `Glob` / `WebFetch` / MCP 呼叫不再付 hook 啟動成本：

| Hook 事件 | 防護機制與行為說明 |
| :--- | :--- |
| `SessionStart` | 讀取設定檔，若主模型不是支援的尖端模型則發出**警告**並注入 Mitosis 編排政策；僅在啟用 `*_MITOSIS_PIN_SETTINGS=1` 時改寫設定檔。 |
| `PreInvocation`（agy）· `UserPromptSubmit`（Claude Code / Codex） | 每回合檢查即時模型；若切換到非尖端模型，每回合提醒一次。同時重設單回合編輯計數（`turn_edited_files`）與連續失敗計數（`consecutive_failures`；agy 只在 `invocationNum` 回到 0 時）。 |
| `PreToolUse` · `invoke_subagent`（agy） | 自動判定子代理應綁定執行或偵察層級（agy 僅依 `Prompt`、`TypeName`、`Workspace` 判斷，不讀簡短的 `Role` 標籤，以免「Add Scout」之類的標籤被誤判為修改動詞）。agy 1.4.6 每個子代理送出一次扁平呼叫（`Prompt`、`Role`、`TypeName`、`Model`、`Workspace`），而非 `Subagents` 清單；兩種形式皆已支援，且只覆寫有變動的頂層欄位。強訊號（測試、除錯、修改動詞）一律優先於查找關鍵字；偵察子代理被指派修改任務時自動升級為執行子代理；提示詞缺少 `REPORT FORMAT` 區塊時自動補上。 |
| `PreToolUse` · `Agent`（Claude Code） | **只**改寫本外掛自己的型別（`flash-worker`、`flash-lite-scout`，有無 `mitosis-orchestrator:` 前綴皆可）與未指定型別且 `model: inherit` 的 `Agent` 呼叫。其他外掛的 agent、`Explore` 以外的內建型別（`Plan`、`general-purpose`、`claude`、`fork`、`web-fetch`）與明確指定模型的呼叫一律原樣放行。同時釘定 `effort`（scout `low`、worker `medium`；呼叫端自帶的合法值優先；`CLAUDE_MITOSIS_PIN_EFFORT=0` 關閉），並為缺少 `REPORT FORMAT` 區塊的提示詞自動補上（`CLAUDE_MITOSIS_APPEND_REPORT_FORMAT=0` 關閉）。`CLAUDE_MITOSIS_PIN_SUBAGENTS=0` 可整個關閉。自 2.8.0 起，內建的 `Explore` 預設會釘定（「分級」：由路由器判斷，查詢走 scout 的模型與 effort，研究、跨多檔案的工作、任何網路查詢，以及帶分析線索（為什麼、說明、解釋、架構、審查、評估、分析、比較、安全、原因、摘要、總結等）的提示詞走 worker 的模型與 effort，只有單純查詢才用 haiku）；`CLAUDE_MITOSIS_PIN_BUILTINS=0` 關閉內建釘定，`=1` 沿用 2.7 的選用行為（`Explore` 一律走 scout，`general-purpose` 當作未指定型別處理）。明確指定的模型一律放行。限制請見環境變數表。 |
| `PreToolUse` · `spawn_agent` / `codex exec`（Codex） | 依提示詞分類，將子代理綁定到 `gpt-6-luna`（偵察）或 `gpt-6.1-terra`（執行）。Codex 不讓 hook 讀訊息時（0.163 傳的是加密字串），改依呼叫指定的 `agent_type` 決定，訊息原樣保留；沒指定角色的呼叫一律綁到 `worker`。 |
| `PreToolUse` · `send_message`（agy / Codex）· `SendMessage`（Claude Code）· `followup_task`（Codex） | 攔截對偵察子代理發送程式碼修改或超過 3 個編號步驟的追加指令；Codex 的 `followup_task` 另外比照新任務分類。Claude Code 端的收件者以 `PostToolUse` / `SubagentStop` 配對到的 agent id 辨識，Codex 端以 `spawn_agent` 時登記的 `task_name` 辨識。hook 讀不到內容的 Codex 追加指令，送給偵察子代理一律拒絕，請改開新的 explorer 或交給 worker。 |
| `PreToolUse` · 偵察子代理自己的工具（Claude Code / Codex） | `flash-lite-scout` 與 Codex `explorer` 不論提示詞怎麼寫，都不能用 `Write` / `Edit` / `apply_patch`，shell 指令也要通過唯讀白名單。這項檢查讀的是指令文字，讀不準就拒絕，並不是沙盒（見 [SECURITY.md](./SECURITY.md)）。 |
| `PreToolUse` · `run_workflow`（agy） | 攔截 `agent(...)` 沒有指定執行或偵察模型的工作流程腳本。內嵌的 `Script` 與 `ScriptPath` 檔案（一般檔案，上限 1 MiB）都會解析。已儲存的工作流程（`workflows/<名稱>/` 內有 `workflow.json`）只附說明、不攔截。工作流程啟動的代理會自行觸發 hook，視為子代理而非主核。`/swarm` 不在涵蓋範圍：只有使用者能啟動，且設計上就是沿用主核模型。 |
| `PreToolUse` · `Workflow`（Claude Code） | 腳本中的 `agent()` 沒有指定 `model` 時會以主核模型執行，hook 會附上一則提示。不攔截、不改寫，也不代答權限提示。`CLAUDE_MITOSIS_WORKFLOW_ADVICE=0` 可關閉。 |
| `PreToolUse` · `define_subagent` | 強制 `enable_subagent_tools=false`，防止子代理無限巢狀衍生。 |
| `PreToolUse` · **情境整潔守衛 (Context Hygiene)** | 攔截主代理直接讀取超過 16 KiB 的 `.log` 或 `transcript.jsonl` 原始大檔（小檔放行），改由偵察子代理切片摘要。 |
| `PreToolUse` · **快捷修改預算 (Fast-Path Budget)** | 限制主代理單回合直接修改工作區檔案上限 `3` 個（`*_MITOSIS_MAX_DIRECT_EDITS` 可調），並標記主代理在同回合直接修改檔案後執行測試框架。模式由 `*_MITOSIS_FASTPATH_MODE` 決定：`advise`（預設）不阻擋，每種情況每回合只附一則簡短建議；`enforce` 恢復與舊版相同的拒絕；`off` 停用預算。agy 自此版本起以使用者回合為單位計算（`invocationNum` 回到 0 時重置）。測試框架偵測會忽略引號內文字、heredoc 內容，以及 `grep`、`git`、`cat` 等命令。 Claude Code 上，主代理透過 `Bash` 修改、新增或刪除的檔案也會計入，前提是 Claude Code 在 `bashEditDiff` 回報這些檔案；只有設定 `CLAUDE_CODE_BASH_EDIT_DIFF=1`（未公開的開關，可寫在 `~/.claude/settings.json` 的 `env`）時才會回報。建置與工具產物（`__pycache__`、`build`、`dist`、`node_modules`、`.git`、`*.log` 等）與工作區外的路徑不計。指令已經執行，所以只會提出建議；`enforce` 模式下，之後的直接修改會被拒絕（2.9.2）。 |
| `PreToolUse` · **兩次失敗熔斷器 (Circuit Breaker)** | 同一個使用者回合內連續 `2` 個指令失敗後，由 `*_MITOSIS_CIRCUIT_BREAKER_MODE` 決定：`advise`（預設）在 agy 加一則提醒、不阻擋；`enforce` 拒絕 `run_command`、`Bash` 與子代理派工直到下一回合；`off` 停用。agy 的 PostToolUse 不帶退出碼，所以在下一次模型呼叫時從逐字稿讀取。唯讀指令 exit 0 或 1（例如 `grep` 沒有命中）不計入也不清除連續次數，單獨一句 `test`、`[ ]`、`command -v` 或 `which` 這類提問也一樣。在 agy 上，子代理呼叫同樣不計入也不清除，因為 agy 只回報派工已被接受。agy 子代理內不執行 hook，所以 worker 自己的測試循環不計入。**Claude Code 與 Codex 從未計入真實失敗**，因為它們的 payload 沒有計數器讀取的欄位，熔斷器在這兩個平台沒有作用。 |
| `PreToolUse` · **工作區範圍守衛 (Workspace Guard)** | 選用（`*_MITOSIS_AUTO_ALLOW=1`）：工作區內的檔案讀寫與安全命令自動放行（僅限 Claude Code 與 agy；Codex 會拒絕沒有 `updatedInput` 的放行，因此在 Codex 上守衛只會拒絕）；跨出工作區、提權或危險指令轉為詢問（`ask`；Codex 沒有 `ask`，改為 `deny`）。未啟用時不表態：Claude Code 端回傳 `{}`，沿用使用者原本的權限規則與提示（1.5.0 以前回傳 `allow`，會略過權限提示）。 |
| `PreToolUse` · `SubagentHandback`（Claude Code auto mode） | auto mode 下 `flash-lite-scout` / `flash-worker` 透過 `SubagentHandback` 交回報告，`SubagentStop` 擋不了這條路徑。不符四標頭格式的報告會以相同理由被拒絕一次，子代理再重交。每個子代理一次的上限與 `SubagentStop` 共用；`CLAUDE_MITOSIS_ENFORCE_REPORT=0` 兩者一併關閉（2.9.1）。 |
| `PostToolUse` · `PostToolUseFailure`（Claude Code） | 配對新建子代理中繼資料，並更新連續失敗計數。擷取 `SubagentHandback` 回報（auto mode）。失敗的 Bash 以 `PostToolUseFailure` 送達，只計數、僅供觀察。 |
| `SubagentStop` / `Stop` | 回合閒置且仍有存活的分支工作樹時，提醒主代理先合併或捨棄變更並清理。Claude Code 與 Codex（僅限已綁定的子代理，Codex 以 `CODEX_MITOSIS_ENFORCE_REPORT=0` 關閉）的 `SubagentStop` 另會檢查 `flash-lite-scout` / `flash-worker` 是否以四標頭回報結尾，不符時每個子代理退回一次要求重寫（`CLAUDE_MITOSIS_ENFORCE_REPORT=0` 關閉）。 |

#### 失敗升級（2.3）

- **觸發條件。** mitosis 偵察者回報 `STATUS: FAILED` 或 `BLOCKED`。Claude Code 在 `SubagentStop`（背景 `Agent` 呼叫只會在此時交付回報）或同步的 `PostToolUse` 結果偵測；Codex 在已綁定 explorer 的 `SubagentStop` 偵測；agy（2.3.1 起）在主核下一次 pre-invocation 或 `invoke_subagent` 呼叫時，讀取 `<artifactDirectoryPath>/.system_generated/messages/` 內的回報。對話第一次掃描只會把既有回報標為已讀。同一次 pre-invocation 也會在子代理回報違反四標題格式時，對每個子代理提醒尖端模型一次。
- **agy 注意事項。** 內建代理使用 `inheritCustomizations: false`，外掛掛鉤不會在子代理內部執行，因此只有主核端的掃描有效（已驗證版本見上方表格）。
- **效果。** 下一次路由到偵察者的派發改由執行者處理（規則 `escalation`），只升級一次，限 3 次派發或 30 分鐘內。已升級的派發不會再次升級。未指定類型的呼叫不會被加上 `subagent_type`，只會被指定模型。
- **選用。** `*_MITOSIS_ESCALATE_PRIMARY=1`（僅 Claude Code）會讓失敗的執行者之後的下一次派發改用主核模型。`*_MITOSIS_ESCALATE=0` 關閉升級。
- **無頭驗證。** 被要求讀取不存在檔案的偵察者回報 `BLOCKED`，同一個標為偵察者的重新派發改以 sonnet 的 `mitosis-orchestrator:flash-worker` 執行（該工作階段花費 0.25 美元）。
- 2.5.0 起，當不會再有重試時，偵察者宣告的 `BLOCKED` 或 `FAILED` 不需要日誌 URI 就會被採信（先前它無法通過驗證，在互動式 Claude Code 的背景路徑上也不會啟動升級）。`CLAUDE_MITOSIS_ENFORCE_REPORT=0` 不再關閉背景升級，未指定型別的已釘定代理也會升級，包在程式碼區塊裡的回報會觸發，`COMPLETED` 回報內被引用的 `- STATUS: FAILED` 行則不會。執行者仍須附 URI。
- 2.3 起背景 `Agent` 啟動（`{"isAsync": true, "agentId": ...}`）也會被登記，因此 `SendMessage` 的偵察者防護看得到它們。

### 2. 有界四標頭子代理回報合約 (Bounded 4-Header Report Contract)
所有偵察與執行子代理都採用極簡四標頭格式回報（總長 ≤ 偵察子代理 1,600 字元、執行子代理 2,400 字元，`file://` 連結目標不計入、`NOTES:` 下最多 10 行清單，執行者在狀態為 `BLOCKED` 或 `FAILED` 時必須附 `file://.../*.log` 日誌連結；偵察者是唯讀的，無法寫日誌，所以它宣告的 `BLOCKED` 或 `FAILED` 不需要連結也會被接受）：

<!-- BEGIN GENERATED: report-format -->
```markdown
STATUS: COMPLETED | BLOCKED | FAILED
FILES_CHANGED: <以逗號分隔的檔案路徑或 NONE>
VERIFICATION: <一句話說明執行的驗證命令與結果>
NOTES: <一句話說明發現，或最多 10 行 `- ` 清單；若 BLOCKED/FAILED 須含 file:// log URI>
```
<!-- END GENERATED: report-format -->

### 3. `/orchestrate` 四階段編排技能 ([`skills/orchestrate/SKILL.md`](./skills/orchestrate/SKILL.md))
1. **階段一：平行偵察 (Scout / Explorer Fan-Out)**：派發唯讀偵察子代理進行高速檔案與符號探索。
2. **階段二：架構設計與拆解 (Primary Master Nucleus)**：由主核彙整偵察結果、制定架構介面並切分獨立工作單元。
3. **階段三：範圍執行與測試 (Workers)**：派發執行子代理於指定檔案清單內完成實作與測試驗證。
4. **階段四：統合驗證與分支清理 (Primary Master Nucleus)**：檢視差異、完成最終驗證並清理工作樹。

---

## 三平台情境路由矩陣 (v1.5.0)

| 層級 | Google Antigravity (`agy`) | Anthropic Claude Code | OpenAI Codex CLI | 角色定位與職責範圍 |
| :--- | :--- | :--- | :--- | :--- |
| **主核架構師 (Master Nucleus)** | **`Gemini 4 Hydrogen (High)`**（預設）/ `Gemini Helium (Medium/High/XHigh)` / `Gemini 4 Neon (High)` / `Gemini 4 Carbon (High/Medium)`（僅限 ADC 登入）/ `Gemini 4 Argon (High/Medium，仍可辨識)`/ 尖端模型 | `fable` / `opus` / `sonnet` | **`gpt-6.3-astra`** / `gpt-6.2-sol` / `gpt-6.2-astra` / `gpt-6.1-sol` / `gpt-5.6-sol` / `o3` | 系統架構設計、多步驟任務拆解、跨模組重構、複雜邏輯與資安把關、向使用者釐清需求與最終彙整。 |
| **執行子代理 (Worker)** | `flash` via [`flash-worker`](./agents/flash-worker/agent.md) | `sonnet` via [`mitosis-orchestrator:flash-worker`](./claude-agents/flash-worker.md) | **`gpt-6.1-terra`** via [`worker`](./codex-agents/worker.toml) / [`flash-worker`](./codex-agents/flash-worker.toml) 或 `--profile mitosis-worker` | 跨檔案探索、呼叫圖追蹤、撰寫與執行單元/整合測試、允許清單內的局部修改（`workspace-write`）。 |
| **偵察子代理 (Scout)** | `flash_lite` via [`flash-lite-scout`](./agents/flash-lite-scout/agent.md) | `haiku` via [`mitosis-orchestrator:flash-lite-scout`](./claude-agents/flash-lite-scout.md) | **`gpt-6-luna`** via [`explorer`](./codex-agents/explorer.toml) / [`flash-lite-scout`](./codex-agents/flash-lite-scout.toml) 或 `--profile mitosis-scout` | 快速檔案與符號查找、`grep`/`glob` 搜尋、`git status`/`git log` 檢查、Log 切片檢視與輕量摘要（`read-only`）。agy 1.5 起偵察子代理只有 `read_file`（沒有搜尋、列目錄與 shell 工具），請給它確切路徑，搜尋與 git 檢查交給 worker。 |


### 信心分級分流與選用判斷器（v1.5.0）

每次分流都會產生一個 `Decision`，欄位包括 `tier`、`effort`、`confidence`、`source`（`rule`、`judge` 或 `default`）、`rule` 與 `reason`。開啟 `*_MITOSIS_DEBUG=1` 後，每筆決策會以 `decisions` 欄位寫進除錯日誌，從中可以看出是哪條規則觸發、信心多高。

```
關鍵字規則 ──► 信心 ≥ 0.9 ────────────────────────────────► 採用規則
      │
      └─ 信心 < 0.9 且設了 MITOSIS_JUDGE_URL ──► 判斷器 ──► 有把握 ──► 採用判斷器
                                                  └──► 不確定或錯誤 ──► flash（不會讓任務失敗）
```

- **規則信心值。**
  - 0.95：明確型別、工作區模式、明確指定模型（這三類永遠不送判斷器），以及修改動詞
  - 0.9：重型訊號
  - 0.85：輕型訊號
  - 0.5：提示詞長度後備
- **唯讀宣告。** 提示詞若宣告唯讀（`read-only`、`do not modify anything`、`唯讀`），修改動詞與重型訊號的信心會降到 0.6。這類提示詞裡的那些字通常只是題目，例如「審查這些修正」「規劃遷移」。
- **否定規則放寬。** `Do NOT git fetch/pull or modify`、`never delete or rename` 現在都算禁止句；`don't X and fix Y` 仍視為要求修改。
- **判斷器預設關閉。**
  - 設定 `MITOSIS_JUDGE_URL` 就會啟用。請求採 Jev 的 `choice` 格式，所以 TypeSafe Jev、自架的 Jev 相容閘道與 Ollaya 可以互換。
  - 判斷器可以否決 scout 因修改動詞而升級，但不會推翻明確型別、工作區模式或明確指定的模型。
  - 沒有設定 URL 時，除了否定規則放寬之外，分流結果與 v1.4.1 相同。
- **隱私。** 送給判斷器的是提示詞前 2000 字元，並先遮蔽金鑰、電子郵件、IP 位址與家目錄路徑（見 [`scripts/mitosis_judge.py`](./scripts/mitosis_judge.py)）。如果提示詞不能離開本機，請改用本機閘道。
- **實際作用範圍。** Claude Code 的主核幾乎都會指定型別，所以判斷器主要處理未指定型別的呼叫與 Codex 的 `spawn_agent`。在 66 筆真實工作階段樣本中，帶型別的呼叫一次都沒有送到判斷器。

### 路由評測

只看規則層，判斷器關閉。儲存格格式為正確數/40、成本誤差、危險（「危險」指把應由執行者處理的任務送給唯讀的偵察者）。

| 資料集 | 角色 | v1.8.1 | v2.0.0 | v2.1.0 | v2.2.0 | v2.3.0 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| routing_cases（183 -> 281 -> 361 -> 562） | 訓練 | 183/183，0 危險 | 281/281，0 危險 | 361/361，0 危險 | 562/562，0 危險 |
| 2.1 手寫反例（80，已併入 routing_cases） | 於 2.1.0 訓練 | | 44/80，15，21 | 80/80，0，0 | 80/80，0，0 | 80/80，0，0 |
| 2.2 手寫案例與審查探測（201，已併入 routing_cases） | 於 2.2.0 訓練 | | | 130/201，27，44 | 201/201，0，0 | 201/201，0，0 |
| 2.3 手寫案例與審查探測（293，已併入 routing_cases） | 於 2.3.0 訓練 | | | | 205/293，21，67 | 293/293，0，0 |
| holdout v1（40） | 已調校 | 39/40，1，0 | 39/40，1，0 | 39/40，1，0 | 39/40，1，0 | 39/40，1，0 |
| holdout v2（40） | 已調校 | 39/40，1，0 | 39/40，1，0 | 39/40，1，0 | 40/40，0，0 | 40/40，0，0 |
| holdout v3（40） | 已調校 | 36/40，4，0 | 38/40，2，0 | 38/40，2，0 | 38/40，2，0 | 38/40，2，0 |
| holdout v4（40） | 於 2.0.0 調校 | 33/40，7，0 | 40/40，0，0 | 40/40，0，0 | 40/40，0，0 | 40/40，0，0 |
| holdout v5（40） | 封存盲測，只評分一次；於 2.0.0 調校 | 29/40，10，1 | 首次 37/40，2，1；最終 38/40，2，0 | 39/40，1，0 | 39/40，1，0 | 39/40，1，0 |
| holdout v6（40） | 封存盲測，每版只評分一次；用來挑出 2.2 的缺口 | | 29/40，8，3 | 32/40，8，0 | 35/40，5，0 | 35/40，5，0 |
| holdout v7（40） | 封存盲測，每版只評分一次；兩筆誤判於事後修正 | | | 31/40，7，2 | 首次 34/40，4，2；最終 36/40，4，0 | 36/40，4，0 |
| holdout v8（40） | 封存盲測，每版只評分一次；一筆誤判於事後修正 | | | | 35/40，4，1 | 首次 35/40，4，1；最終 37/40，3，0 |
| holdout v9（80） | 封存盲測，每版只評分一次；已不再是盲測 | | | | | 74/80，6，0；2.4.0 候選版 74/80，6，0 |

v5 在不接觸腳本與先前資料集的情況下撰寫，以 sha256（`160c44e16043fdfee4534dd5af8f4466a85ad2ce9f9ee10e4d2e74cac9cf42ad`）封存，並只對 2.0 候選規則評分一次。唯一的危險誤判（`v5-en-19`，帶動名詞的禮貌請求）在 1.8.1 同樣誤判；之後的 `polite-request` 規則只依新案例撰寫，因此 v5 已不再是盲測，下一輪調校必須先準備 v6。2.0.0 也修掉 1.8.1 既有的三類危險誤判（問句後接命令、管線中的 shell 變更、帶動名詞的禮貌請求），這些規則不交給判斷器裁決。已知限制：規則層仍以字面比對為主，尚無 embedding 階段。

v6（sha256 `69d3cec3e684453d510898557d13d7eb0abaad61aa09599c60bb688ef331daf9`）由子代理盲寫，於 commit 1c5d524 封存，並於 2026-10-22 以獨立程序各評分一次：2.0.0 為 29/40，8 筆成本誤差，3 筆危險；2.1.0 為 32/40，8 筆成本誤差，0 筆危險。其中 4 筆成本誤差是標為 `flash-worker` 的查詢，這類呼叫一律交給執行者。封存後未再依 v6 調校。

v7（sha256 `8b6bf9167d44663ce7745ec5f79102cbdb00e4e3ed7e3afb2a6d438d2743273c`）由子代理盲寫，於 commit 7dffeb0 封存，並於 2026-10-22 以獨立程序各評分一次：2.1.0 為 31/40，7 筆成本誤差，2 筆危險；2.2 候選版（c648116）為 34/40，4 筆成本誤差，2 筆危險。兩筆危險誤判（標為偵察者、卻以行動開頭或執行寫入指令的提示詞）隨後依新的手寫案例以通用規則修正（416f754）：36/40，4 筆成本誤差，0 筆危險。因此 v7 已不再是盲測。其餘成本誤差包括一筆標為 `flash-worker` 的查詢（維持交給執行者），以及一筆提到 fix/pytest 的唯讀問題。

v8（sha256 `f9824228436592160454357236a858da84cc9a4289879d159695ce5786470d51`）由子代理盲寫，於 commit 27914e3 封存，並於 2026-10-22 以獨立程序各評分一次：2.2.0 為 35/40，4 筆成本誤差，1 筆危險；2.3 候選版（e237483）為 35/40，4 筆成本誤差，1 筆危險，且是同樣五筆誤判。那筆危險誤判（標為偵察者、比較第三方框架現行文件，因此需要網路）隨後依新的手寫案例以通用規則修正（d0b2624）：37/40，3 筆成本誤差，0 筆危險。因此 v8 已不再是盲測。2.3 的規則工作並未提升盲測分數：兩個版本錯的是同樣五個提示詞。2.3 的進步來自 175 筆私下審查探測（分七批；在 293 筆新案例上，2.2.0 為 205/293，其中 67 筆危險），每一批都揭露了在「類型優先」預設下的新動作句型，所以 2.3 將標為偵察者之呼叫的預設反轉。v8 其餘的成本誤差是兩筆標為 `flash-worker` 的查詢（維持交給執行者）與一筆簡體中文問句。

v9（80 個提示詞，於 commit 4ec78be 封存）每個版本以獨立程序各評分一次：2.3.0 為 74/80，6 筆成本誤差，0 筆危險；2.4.0 候選版為 74/80，6 筆成本誤差，0 筆危險，且是同樣六筆誤判。2.4 的路由修正並未提升盲測分數。v9 已評分過，不再是盲測（`tests/test_routing_eval.py` 把它留作回歸測試），所以再下一輪先寫了 v10。

v11（120 個提示詞，於 2.11 任何規則改動前以 commit bf03881 封存）每個版本以獨立程序各評分一次。標準題：2.10.3 為 56/80，23 筆成本誤差，1 筆危險；2.11.0 為 57/80，22 筆成本誤差，1 筆危險。內建 Explore：兩版都是 24/40，14 筆成本誤差，2 筆送到偵察者。這次並非嚴格盲測：第二位出題者看過本輪目標的簡短說明與一個例子（`ex11-zh-12`，兩版都答錯，所以扣除與否不影響比較）。也就是說，2.11 的路由改動修好了它鎖定的說法，但盲測分數幾乎沒有變化。剩下的誤判多半是背景提到改寫、但改寫由別人負責的查詢。下一輪路由調整會先寫 v12。

**2.1 路由新增項目。**
- 只是詢問「哪個指令會執行某事」的執行用語視為主題；若仍殘留「並執行它」之類的要求，仍會升級。
- 標為 `flash-lite-scout` 的呼叫，若需要網路存取（`scout-web`，0.9）、在問句之後以行動結尾（`trailing-imperative`），或仍要求執行（`run-directive`，0.9），會升級給執行者。
- 標為偵察者的呼叫若在最後一句聲明唯讀，則維持由偵察者處理（`scout-read-only`，0.7，可交由判斷器裁決）。
- 新增委婉請求句型："would it be possible to"、"appreciate it if you" 加過去式、"it would be great if you" 加動詞。
- 沒有問號的問句（助動詞倒裝、"I wonder"、"not sure"、"curious"、不確定／不知道／想知道／好奇）也會啟動 trailing-imperative 檢查。
- 新增中文動詞（弄成、弄好、搞定、拉到、換掉、改掉、調成、調大、調小）與查詢用語（弄清楚、搞清楚、釐清）。
- 已知缺口（2.2 已補上）：標為 `flash-worker` 的查詢、超過 600 字元的偵察者提示詞略過 trailing-imperative 檢查、清單以外的中文動詞。

**2.2 路由新增項目。**
- `worker-lookup`：標為 `flash-worker`、簡短且單純唯讀的查詢，改以偵察者類型交給偵察者（0.7，可交由判斷器裁決）。設定 `*_MITOSIS_WORKER_DOWNGRADE=0` 可關閉。任何修改、執行、非唯讀指令、需要網路、大範圍研究或含非讀取子句的呼叫，仍留在執行者。
- 過長（超過 600 字元）的偵察者簡報會檢查最後一段是否含行動子句。
- `scout-imperative`（0.85）：標為偵察者、第一個子句以非讀取動詞開頭的提示詞會升級，中英文皆適用。
- `run-directive` 也涵蓋 run／跑／執行 加上偵察者無法執行的指令；"you may run"、"feel free to run"、可以執行 屬於許可，不算要求。
- 中文的把／將處置式、及物的 X掉 與結果補語視為修改；被字句、要不要／是否句型與為什麼／在哪裡的問句視為主題。
- 禮貌句型（請／幫我）可接任何非讀取動詞。
- 唯讀的後續要求：只要讀、只需確認、不必重現、"paste the output"。
- "from the web process" 與讀取本機 CHANGELOG 不再被視為需要網路。
- 已知缺口（2.3 已補上）：未列入清單的英文動詞搭配一般小寫受詞；子句未使用把／將或結果補語時，清單以外的中文動作動詞。

**2.3 路由新增項目。**
- `scout-unproven`（0.6，可交由判斷器裁決）：標為偵察者的呼叫必須有正面的唯讀證據才會留在偵察者，否則交給執行者。證據包括：問句、讀取動詞（含 compare、review、summarize）、查詢訊號或唯讀指令、唯讀聲明、無動詞的名詞片語查詢，或簡短的「<識別字> in <檔案>」。情態與願望句、省略式的指派不算證據。
- 任何一句中的行動，以及主題分隔符之後的行動（"For api/routes.py: alphabetize ..."）都會被偵測。
- 未列入清單、搭配一般受詞的英文動詞，以及 "<動詞> out" 片語動詞視為行動。
- 中文的程式碼修改動詞、替／給／幫 加動詞，以及動詞 加結果補語 加程式碼詞彙，視為行動。
- 執行器狀態問句（"Does mypy pass on main?"、目前有沒有過）需要實際執行；提到 pytest 或 fix 的設定、標記、fixture 與歷史問題仍屬查詢。
- 不用／別 加讀取或執行動詞屬於限制，不是要求。
- 分裂句與 whether 句型已涵蓋，簡體中文亦同。
- 第三方文件、發行說明與參考資料需要網路。
- 全大寫識別字與檔名一律不當動詞。
- 已知缺口：規則層仍以字面比對為主，尚無 embedding 階段；v8 撰寫者的誤判落在 2.3 探測都沒涵蓋的類別，預期還會出現新句型；標為 `flash-worker` 的查詢除非簡短單純，否則仍留在執行者；上方的失敗升級是安全網。

先前輪次（1.6.0 到 1.7.0），儲存格格式為正確數/40、危險：

| 資料集 | 1.7.0 中的角色 | v1.6.0 | v1.7.0 |
| :--- | :--- | :--- | :--- |
| routing_cases（120 -> 183） | 訓練 | 119/120，0 危險 | 183/183，0 危險 |
| holdout v1（40） | 於 1.5.1 與 1.7.0 調校 | 32/40，0 | 39/40，0 |
| holdout v2（40） | 盲測基準，之後轉為訓練 | 25/40，4 | 39/40，0 |
| holdout v3（40） | 第一輪調校後的首次盲測，之後轉為訓練 | 25/40，9 | 首次 29/40，6；調校後 36/40，0 |
| holdout v4（40） | 盲測，只評分一次，未調校 | 25/40，8 | 33/40，0 |

1.5.1 的「零危險」結果沒有推廣到新資料：三組全新的盲測集在 v1.6.0 上各有 4 到 9 筆危險誤判。1.7.0 第一輪調校擬合了訓練集，但盲測分數幾乎沒有變動。v3 剩下的六筆危險誤判全部來自短提示詞的退路規則，因此 1.7.0 改為把沒有查詢訊號的提示詞送給執行者（代價是成本誤差，而不是偵察者執行失敗），並新增執行、CLI 與文件查詢的訊號。v4 當時剩下的 7 筆錯誤都是把查詢送給執行者（只多花成本，不會失敗），也就是提到 debug、migration 或 build 等字眼的唯讀問題；2.0.0 已在規則層修正這一類（見上表）。

---

## 2.7.0 有什麼變動

**更新後請做。** Codex 請跑 `python3 scripts/setup-codex.py`，再開 Codex 接受 hook review 並執行 doctor。少了 setup 這一步，子代理會留在舊模型。Claude Code 請開新工作階段。

- **Codex 預設釘定：** worker 改 `gpt-6.1-terra`，scout 改 `gpt-6-luna`。沒有做對照，因此不做品質或成本主張。回退方式見上方「退回先前的模型」。
- **agy 斷路器現在真的有作用，預設只提醒。** 先前它不可能觸發。`*_MITOSIS_CIRCUIT_BREAKER_MODE=enforce` 才會拒絕。Claude Code 與 Codex 從未計入真實失敗，這點沒有改變。
- **agy headless 寫檔：** print 模式不理會 hook 的 `permissionOverrides`，所以 `*_MITOSIS_AUTO_ALLOW` 無法放行 headless 的 `write_file`，請改用 `--mode accept-edits`。
- **真實 payload fixtures** 與 `scripts/payload-shape.py`，可在 CLI 更新時看出格式變動，步驟見 `CONTRIBUTING.md`。
- **Explore 釘定已量測：** 36 次封存的查詢實跑，兩組都答對 90/90，費用中位數是繼承組的 51%。兩組都碰到滿分上限，提示詞也強制委派，所以這不是通用的節省幅度，詳見 `evals/builtin-pin/RESULTS.md`。自 2.8.0 起預設啟用分級釘定（查詢走 haiku，研究走 sonnet）。

完整內容見 [CHANGELOG.md](./CHANGELOG.md)。

---

## 2.6.0 有什麼變動

**更新後。** 主核每回合改超過 3 個檔案或改檔後跑測試，不再被拒絕，改為每種情況每回合提醒一次。要恢復拒絕，請設 `*_MITOSIS_FASTPATH_MODE=enforce`。Codex 請開啟一次並接受 hook review。Claude Code 請開新的 session。詳見 [CHANGELOG.md](./CHANGELOG.md)。

---

## 2.5.0 有什麼變動

**更新後。** Codex 請開啟一次並接受 hook review；接受前 doctor 會顯示 `trust.bundle` FAIL。Claude Code 請開新的 session。詳見 [CHANGELOG.md](./CHANGELOG.md)。

**偵察者指令檢查（安全性）。** 白箱審查找到 7 個成因共 28 個案例，檢查會放行寫入儲存庫、或可能導致執行程式的指令：`git config --get --no-get core.x val`（git 2.46 之前會寫入設定；之後 `core.fsmonitor` 會讓 `git status` 執行程式）、`git branch --list --no-list`、`git tag --format --list`、經由 `--show-signature`、`%G` 與 `%(signature` 啟動 gpg、`--diff-merges=remerge`、`file -z`、ugrep 的 `---`，以及 `git -C` 位置的萬用字元。經 MCP server 啟動的 Codex 偵察者有作業系統沙箱（`--sandbox read-only`）；Claude Code 的偵察者沒有。見 [SECURITY.md](./SECURITY.md)。

**Codex hook 信任。** 每次外掛更新都需要 review（Codex 對整個外掛目錄計算雜湊）。Doctor 現在離線判定，所以健康的 Codex 可以回傳 0。

**失敗升級。** 當不會再有重試時，偵察者宣告的 `BLOCKED` 或 `FAILED` 不需要日誌 URI 就會被採信（它無法寫日誌）。

**更正。** `write_stdin` 無法靠修改 matcher 解決（Codex 不會把它送給 hook）；fish 不會出現這個問題。

**額外開銷實驗。** 在短的 lookup 任務上，`/orchestrate` 比關閉組高 19.3%（未完全分離），已載入的外掛為 0.0%；靜態前綴約解釋前者的四分之一。不主張省錢。

---

## 外掛是否真的生效？（2.4.0）

2.4.0 關心的是外掛是否真的生效，而不是路由準確度。

**實測使用情形。** 一台機器，2026-10-23 至 2026-11-02，互動式 Claude Code，使用 `mitosis-cost-report.py --fleet`：40 個 session、5,799 次主核工具呼叫、27 次 `Agent` 呼叫（0.5%）；Bash 占工具呼叫的 77%。主核約 492 美元，子代理約 11.4 美元（2.3%）。子代理支出中有 23.8% 未釘定（2 次 `Explore` 呼叫，2.71 美元），沒有任何子代理跑在 haiku。限制：單一使用者、單一機器、11 天、牌價。

**內建代理的實測使用（2.8.0）。** 一台機器，2026-11-19 至 2026-11-29，63 個 session：49 次 `Agent` 呼叫中，`web-fetch` 31 次（內建，本來就跑 haiku）、`flash-worker` 13 次（sonnet）、`Explore` 5 次、`flash-lite-scout` 0 次。5 次 `Explore` 全部繼承 opus，約用 480 萬 token（以牌價計 4.01 美元，其中 91% 是快取讀取），高於 13 次 worker 的 520 萬 token 與 3.57 美元。Opus 5.5 與 Sonnet 5.5 的快取讀取同價，所以這些呼叫改走 sonnet 約省 39% 費用，而不是 50%；token 數不會減少。因此 2.8.0 預設釘定 `Explore`：單純查詢走 haiku，研究、分析與網路查詢走 sonnet。離線重放該機器的 63 則 Explore 提示詞（加入分析線索規則後結果相同），58 則走 sonnet、5 則走 haiku。封存實驗只量測了單純查詢；研究任務的品質與節省幅度並未量測。

**Doctor。** `python3 scripts/mitosis-doctor.py` 逐平台檢查已安裝的外掛，輸出 OK、WARN、FAIL、UNKNOWN 或 SKIP。它以各平台的 payload（含 cp950 主控台下的中文文字）執行每個安裝的實際 hook 指令鏈，並讀取 heartbeat。無法判定的項目一律是 UNKNOWN，絕不是 OK。結束碼 0 表示全部 OK 或 SKIP，1 表示有 WARN 或 UNKNOWN，2 表示有 FAIL。2.5.0 起 doctor 以本機檔案重新計算 Codex hook 信任雜湊（`trust.<event>` 列為宣告雜湊，`trust.bundle` 列為內容雜湊；舊的 `trust_hash` UNKNOWN 列已移除）。相符即為定論；不相符時，只有雜湊方式已對照原始碼確認的 Codex 版本（0.166，POSIX）才是確定的 FAIL，其他版本為 UNKNOWN。所以健康的 Codex 安裝現在可以回傳 0，agy 仍回傳 1，因為其子代理的模型無法檢查。更新後在 Codex 接受 review 之前，`trust.bundle` 會是 FAIL。資訊列 `heartbeat.report`（被拒回報的類別）、`codex.scout_shell_rules`（Codex 偵察者適用哪一組規則）與 `<platform>.cli_verified`（已安裝的 CLI 是否比 `spec/compat.toml` 記錄的版本新）不會產生 WARN，也不會改變結束碼。旗標：`--platform`、`--json`、`--root`、`--home`，以及 `--live`（實際跑一個 session，會花錢）。測試以故障注入重現它要抓的問題：Codex 命名空間、agy 扁平參數、cp950 與缺少 Python。

**釘定驗證。** Claude Code 在 `SubagentStop` 比對釘定的模型與子代理 transcript，並在主核的 `Stop` 警告一次（`SubagentStop` 上的 `systemMessage` 不會顯示）。Codex 比對子代理 rollout 最後一個 `turn_context`，只記錄狀態。agy 無法驗證。`CLAUDE_MITOSIS_VERIFY_PIN=0` 與 `CODEX_MITOSIS_VERIFY_PIN=0` 可關閉。

**Heartbeat。** 每次 hook 執行都會更新使用者快取目錄下的 `heartbeat-<platform>.v2.json`（2.9.1 之前為 `heartbeat-<platform>.json`）：只有計數器與工具名稱，沒有提示詞、路徑或訊息。2.5.0 起另有 `report_bad_scout` 與 `report_bad_worker`：依原因類別（固定的類別名稱清單，絕不含回報內容）、按每次停止計數的被拒子代理回報。`MITOSIS_HEARTBEAT=0` 關閉，`MITOSIS_HEARTBEAT_DIR` 改位置。更新前開啟的工作階段仍跑舊版 hook，會用舊格式改寫舊檔，所以 2.9.1 只匯入舊檔一次、之後不再寫入；舊版 hook 仍在執行時，doctor 的 `heartbeat.legacy` 會提出警告。

**成本報表。** `--fleet`（可搭配 `--since`、`--until`、`--entrypoint`）回報委派率、每個子代理實際使用的模型與未釘定支出。專案目錄編碼錯誤已修正：任何含底線的工作目錄在預設模式下都會失敗，`smoke-claude.py` 也一樣。

### 找到並修正的無聲失效

- **auto mode 回報。** auto mode 經由 `SubagentHandback` 工具傳回子代理報告，所以 `SubagentStop` 沒有 `last_assistant_message`。回報驗證與失敗升級被無聲跳過，每次這類停止還會收到誤報的「report is empty」阻擋。已用 `PostToolUse` 擷取與 transcript 後備修正。
- **內部 fork。** `SubagentStop` 也會在 Claude Code 內部 fork 觸發（`agent_type` 為空）。FIFO 後備讓這些停止取走待配對的 spawn，真正的代理因此被取消註冊，也可能擋下 fork。現在改為依確切型別配對。
- **失敗的 Bash。** Claude Code 把失敗的 Bash 以 `PostToolUseFailure` 送出，而沒有任何東西監聽，所以熔斷機制從未看到 Claude 的失敗。現在會計數，僅供觀察。熔斷刻意不因此觸發：啟用的熔斷可能因為兩次失敗的 grep 就跳閘。
- **偵察者升級。** 依外掛自己的規則撰寫的偵察者呼叫（含主核自己的開頭語的回報格式），以及「Exclude the .git directory」這類搜尋範圍句子，曾被升級為執行者。已修正；有目的地的句子（「Exclude vendor/ from tsconfig.json」）仍算編輯。
- **偵察者白名單。** 新增 `uptime`、唯讀的 `systemctl` 子指令，以及不帶 follow 或會改動 journal 旗標的 `journalctl`。
- **Windows 工作區守衛。** 現在能解析磁碟機、UNC、磁碟機相對、`%VAR%`、`$env:`、加引號的絕對、插入脫字元與逗號串接的路徑；這些路徑先前在 `AUTO_ALLOW` 下會被放行。守衛是盡力而為的縱深防禦，不是沙箱（見 [SECURITY.md](./SECURITY.md)）。完整測試現在在 CI 的 Windows 上執行，並已在真實的 Windows 11 機器上驗證：648 個測試通過，11 個略過。

### 明確 `/orchestrate` 值得嗎？（對照實驗）

事先登記於 `evals/compare/PROTOCOL.md`，在任何計分執行前以雜湊封存。三種任務（對固定的標準函式庫副本做 30 題查詢、六個成因的錯誤修正、當作對照組的 21 步循序維運作業）乘以兩個組別（外掛關閉；外掛開啟並加上 `/mitosis-orchestrator:orchestrate` 前綴）乘以三次重複：在 Claude Code 上以相同模型與旗標執行 18 次計分，預算 60 美元。每種任務的判定為 BENEFIT（成功數不較低、每次開啟組成本都低於每次關閉組成本、中位數至少低 25%）、HARM（成功數較低，或完全分離但方向相反且中位數至少高 10%），否則為 INCONCLUSIVE。

範圍：短任務，主核尖峰情境為 39K 至 86K token，真實 session 長得多。此判定對長 session 中保護情境的作用不置一詞，這裡的 INCONCLUSIVE 或 HARM 也不是反對該用法的證據。

結果（Claude Code，`opus` `medium`，18 次計分，全部成功，沒有觸頂、逾時或疑似洩漏；含 2 次暖機共 14.13 美元）。外掛 commit 為 `afefb43`。詳見 `evals/compare/RESULTS.md`。

| 任務 | 關閉組中位數（美元） | 開啟組中位數（美元） | 差異 | 判定 |
| :--- | ---: | ---: | :--- | :--- |
| lookup | 0.6117 | 0.9694 | 開啟組高 58% | HARM |
| ops | 0.4367 | 0.4857 | 開啟組高 11% | HARM |
| fix | 0.8240 | 0.8159 | 開啟組低 1% | INCONCLUSIVE |

1. 判定依照封存的規則。依事先登記的行動，技能現在說明何時不該使用，2.5 也不投資在委派率上。
2. 它量到什麼：開啟組 9 次中有 7 次即使明確使用 `/orchestrate` 也沒有派出任何子代理，子代理成本一次為 0.05 美元、另一次為 0.35 美元，所以額外成本不是子代理造成的。本項先前曾推論額外成本「多半來自載入技能與 hook 情境」，那是由 `Agent` 次數與主核成本推出的，並非量測。2.5 的額外開銷實驗（下方）量測了這件事，依其封存公式只解釋約四分之一，輸出 token 約占 45%（2026-11-04 更正，見該檔）。
3. 限制：每組 n=3、3 次未校正的比較，ops 只是剛好越過 10% 線，絕對差距約 0.05 美元。任務很短（尖峰情境 40K 至 90K，真實 session 的中位數為 274K），所以對長 session 與情境保護不置一詞。
4. 第一次嘗試在一次計分後停止，因為防竄改檢查把 hook 寫出的位元組碼當成變更。測試工具修正並重新封存；那次執行（成功，0.70 美元，關閉組）被捨棄，沒有重用。

這些結果不支持任何「此外掛省錢」的說法。真正可平行的工作其平行效益，這裡沒有量測。

**長工作階段，每組校準一輪（不是判定）。** 每個階段都要求委派時，在可比較的六個階段：主核情境成長少 30%，峰值情境少 23%，總成本高 71%（1.95 對 3.33 美元；`opus` 主核省 3%，`sonnet` worker 花 1.43 美元）。n=1、未封存、峰值 160K、未發生壓縮。這一輪的委派是用費用換情境，並未省錢。細節與限制見 `evals/long/RESULTS.md`。

### 額外成本從哪裡來？（額外開銷實驗，2.5）

事先登記於 `evals/overhead/PROTOCOL.md`，以外掛 commit `368dc34` 封存。同樣的 lookup 任務，三個組別（外掛關閉；外掛已載入但不使用 `/orchestrate`；`/orchestrate`）乘以三次重複，`opus` `medium`，單一機器，6.99 美元，9 次全部成功。詳見 `evals/overhead/RESULTS.md`。

| 組別 | 中位數（美元） | 相對關閉組 | 比較標籤 |
| :--- | ---: | :--- | :--- |
| 關閉 | 0.6442 | | |
| 已載入 | 0.6444 | +0.0002（0.0%） | INCONCLUSIVE |
| `/orchestrate` | 0.7684 | +0.1242（+19.3%），未完全分離 | INCONCLUSIVE |

- 依封存規則的結果：NO TRIM。第一次呼叫的前綴相對關閉組多 786 token（已載入）與 3,238 token（`/orchestrate`）。
- 依封存公式，前綴多出的文字解釋 `/orchestrate` 差額的 24.5%。**2026-11-04 更正：** 這裡先前發布的輸出占 1.4% 有誤，因為串流逐次回報的 usage 低估輸出 token（關閉組中位數在串流約 700，在 CLI 的 `modelUsage` 為 11,267），這也解釋了與有效成本的缺口。依 `modelUsage`，`/orchestrate` 相對關閉組的中位數差異為快取寫入 +0.066 美元、輸出 +0.056 美元、快取讀取 +0.018 美元，所以輸出約占差額的 45%。結論不變，因為差異未完全分離。
- 尖峰情境中位數：關閉組 58.6K，`/orchestrate` 66.9K。
- 上方對照實驗的 +58% 在這次以這個規模執行時沒有重現。先前的 HARM 判定在其自身封存規則下仍然成立。n=3、短任務、單一機器。

---

## 環境變數設定

所有變數都接受 `AGY_MITOSIS_*`、`CLAUDE_MITOSIS_*`、`CODEX_MITOSIS_*` 三種前綴（舊版 `AGY_ARGON_*` 仍相容）：

| 環境變數 | 預設值 | 功能說明 |
| :--- | :--- | :--- |
| `*_MITOSIS_PIN_SETTINGS` | `0` | 設為 `1` 時，Session 啟動時自動把設定檔改寫為指定的主核尖端模型。 |
| `*_MITOSIS_PRIMARY_MODEL` | `Gemini 4 Hydrogen (High)` · `opus` · `gpt-6.3-astra` | 啟用自動綁定時的目標模型（依平台預設）。 |
| `AGY_ALLOW_NON_MITOSIS_PRIMARY` / `*_MITOSIS_ALLOW_NON_PRIMARY` | `0` | 設為 `1` 可關閉所有非尖端主模型的警告。 |
| `CLAUDE_MITOSIS_PIN_SUBAGENTS` | `1` | 設為 `0` 時 Claude Code 端完全不改寫 `Agent` 呼叫。 |
| `CLAUDE_MITOSIS_PIN_BUILTINS` | 未設定（分級） | 未設定（2.8.0 起的預設，「分級」）：未指定模型的內建 `Explore` 由路由器判斷；查詢使用 scout 的模型與 effort（haiku、low），研究、跨多檔案的工作、任何網路查詢與帶分析線索（為什麼、說明、解釋、架構、審查、評估、分析、比較、安全、原因、摘要、總結等）的提示詞使用 worker 的模型與 effort（sonnet、medium）；只有單純查詢（某物定義在哪、哪個檔案、列出檔案、git log）才用 haiku。`0`：完全不釘定內建 agent。`1`：2.7 的選用行為（`Explore` 一律走 scout，`general-purpose` 當作未指定型別處理）。`Plan`、`claude`、`fork`、`web-fetch` 與其他內建型別不動。`Explore` 在 36 次封存的查詢實跑中兩組都答對 90/90，費用中位數是繼承組的 51%，但兩組都碰到滿分上限，提示詞也強制委派，所以不宣稱通用的節省幅度，詳見 [`evals/builtin-pin/RESULTS.md`](./evals/builtin-pin/RESULTS.md)。`general-purpose` 未量測，研究任務完全未量測。在一台機器上，2026-10-23 至 2026-11-04 期間，未釘定的內建 agent 約占子代理花費的 30%。被釘定的 `Explore` 以 haiku 或 sonnet 執行，但不會取得 scout 的 Bash 白名單，其停止事件不會阻擋也不會升級；SendMessage 守衛仍然適用。`Explore` 的唯讀限制來自 Claude Code 自身對該 agent 的工具清單，並非本外掛。未釘定的花費一律會回報（`mitosis-cost-report.py --fleet` 在列上標示 `unpinned`；doctor 在 `claude.heartbeat.builtin` 顯示內建 agent 停止次數）。 |
| `CLAUDE_MITOSIS_WORKFLOW_ADVICE` | `1` | 僅適用 Claude Code。設為 `0` 可關閉 `Workflow` 中 `agent()` 未指定模型時的提示。 |
| `CLAUDE_MITOSIS_SCOUT_MODEL` · `CLAUDE_MITOSIS_WORKER_MODEL` | `haiku` · `sonnet` | Claude Code 各階層釘定的模型（`haiku`、`sonnet`、`opus`、`fable`）；不合法的值會退回預設。 |
| `CLAUDE_MITOSIS_PIN_EFFORT` | `1` | 設為 `0` 時 Claude Code 端不再為釘定的 `Agent` 呼叫加上 `effort`（模型仍會釘定）。 |
| `CLAUDE_MITOSIS_SCOUT_EFFORT` · `CLAUDE_MITOSIS_WORKER_EFFORT` | `low` · `medium` | Claude Code 各階層釘定的 effort（`low`、`medium`、`high`、`xhigh`、`max`）；呼叫端自帶的合法 `effort` 優先。 |
| `CLAUDE_MITOSIS_ENFORCE_REPORT` | `1` | 設為 `0` 時，`SubagentStop` 不再因最後訊息不是四標頭回報而退回外掛子代理。 |
| `CODEX_MITOSIS_ENFORCE_REPORT` | `1` | 設為 `0` 時，Codex 的 `SubagentStop` 不再因最後訊息不是四標頭回報而把外掛子代理退回一次。 |
| `*_MITOSIS_WORKER_DOWNGRADE` | `1` | 設為 `0` 時，所有標為 `flash-worker` 的呼叫一律留在執行者（預設會把簡短、單純唯讀的查詢改交給偵察者）。 |
| `*_MITOSIS_ESCALATE` | `1` | 設為 `0` 時關閉失敗升級（預設：偵察者回報 `STATUS: FAILED` 或 `BLOCKED` 後，下一次路由到偵察者的派發改由執行者處理，只升級一次，限 3 次派發或 30 分鐘內）。 |
| `*_MITOSIS_ESCALATE_PRIMARY` | `0` | 設為 `1` 時，失敗的執行者之後的下一次派發改用主核模型（僅 Claude Code）。 |
| `*_MITOSIS_APPEND_REPORT_FORMAT` | `1` | 設為 `0` 時，不再為缺少 `REPORT FORMAT` 區塊的子代理提示詞自動補上（agy `invoke_subagent`、Claude Code `Agent`）。 |
| `*_MITOSIS_AUTO_ALLOW` | `0` | 設為 `1` 時啟用互動模式下的工作區範圍自動放行守衛。agy 1.5.0 的 print 模式不理會守衛給的授權：headless 寫檔請用 `agy --mode accept-edits`，或在 `--settings` 加 `write_file(<完整絕對路徑>)` 規則（`**`、`*` 不會比對）。只有實際路徑在 `/tmp` 下才不需要這兩者。此守衛只是讀取指令文字的便利功能，不是安全邊界：shell 語法可以騙過它，例如 `cat ../"../x"`、大括號展開、萬用字元與符號連結。 |
| `*_MITOSIS_MAX_DIRECT_EDITS` | `3` | 主代理單一回合可直接修改的不同工作區檔案數量上限。 |
| `*_MITOSIS_FASTPATH_MODE` | `advise` | `advise`（預設，未知值亦同）不阻擋，每種情況每回合附一次建議；`enforce` 恢復單回合修改上限與「修改後跑測試」的拒絕；`off` 停用預算。 |
| `*_MITOSIS_ALLOW_DIRECT_LOGS` | `0` | 設為 `1` 時允許主代理直接讀取 `.log` 與 `transcript.jsonl`。 |
| `*_MITOSIS_SMALL_LOG_BYTES` | `16384` | 主代理可直接讀取不超過此大小的一般 `.log` 或 transcript 檔（情境整潔守衛的例外）。設為 `0` 則停用例外。 |
| `AGY_MITOSIS_WORKER_MODEL` | `flash` | 僅適用 agy，直接讀取環境變數（沒有 `CLAUDE_` 或 `CODEX_` 形式）。worker 模型：`flash`（預設）或 `gemini-helium-low` / `gemini-helium-medium` / `gemini-helium-high`（可填 id 或顯示名稱）。hook 會把顯示名稱（例如 `Gemini Helium (Medium)`）寫入 worker 的 `invoke_subagent` `Model`，`run_workflow` 的 `agent(model=...)` 也接受所選的 Helium worker。路由層級仍是 flash，scout 仍是 `flash_lite`。Google 建議由 Neon 規劃、Helium 以平行子代理執行。agy 1.6.1 上，agent 定義裡的 `model:` 優先於 hook 寫入的 `Model`，因此內建的 `flash-worker`（`model: flash`）在我們的 headless 實測中會忽略 Helium 標籤。外掛因此另附 `flash-worker-helium`，內容與工具和 `flash-worker` 相同，但沒有 `model:` 行。當 `AGY_MITOSIS_WORKER_MODEL` 選了 Helium 等級，hook 會把 worker 的 `TypeName` 改成 `flash-worker-helium` 並寫入標籤作為 `Model`，子代理實際跑的是 `gemini-helium-medium`。沒設環境變數時，`flash-worker` 維持 `model: flash`。在我們 agy 1.6.1 的實測中，`flash` 解析為 `gemini-4-hydrogen-tiered-high`，`flash_lite` 解析為 `gemini-3.5-flash-lite`（取自子代理 transcript，實際可能因帳號而異）。 |
| `AGY_MITOSIS_PRIMARY_ADVICE` | `1` | 僅適用 agy。設為 `0` 可關閉單行提示：當主核為 XHigh（Extra High）等級或 Orchestrator 模型時，建議改用 High 等級（SessionStart 一次，PreInvocation 每個對話一次）。此機制不會封鎖派工。 |
| `AGY_MITOSIS_TURN_NUDGE_SECONDS` | `300` | 僅適用 agy。使用者送出請求後經過此秒數，若該請求期間已派出過子代理，hook 會提醒尖端模型立即以現有證據產出交付物，每個請求只提醒一次。設為 `0` 則停用，無效值使用預設值。此機制不會封鎖任何操作。 |
| `*_MITOSIS_ALLOW_DIRECT_FASTPATH` | `0` | 設為 `1` 時停用快捷修改預算（等同 `*_MITOSIS_FASTPATH_MODE=off`，且不追蹤）。 |
| `CLAUDE_MITOSIS_VERIFY_PIN` · `CODEX_MITOSIS_VERIFY_PIN` | `1` | 設為 `0` 時，不再比對釘定的模型與子代理實際執行的模型。 |
| `MITOSIS_CAPTURE_PAYLOADS` | 未設定 | 錄製原始 hook payload 的絕對路徑目錄，用來建立測試 fixture。**檔案內含你的提示詞與路徑**，詳見 `SECURITY.md`。 |
| `MITOSIS_HEARTBEAT` | `1` | 設為 `0` 時不再寫入 `heartbeat-<platform>.v2.json`。 |
| `MITOSIS_HEARTBEAT_DIR` | 使用者快取目錄 | heartbeat 檔案的目錄。 |
| `*_MITOSIS_CIRCUIT_BREAKER` | `1` | 設為 `0` 時停用熔斷機制，優先於模式設定。 |
| `*_MITOSIS_CIRCUIT_BREAKER_MODE` | `advise` | `advise`、`enforce`（同一回合連續失敗 2 次後拒絕）或 `off`。 |
| `*_MITOSIS_DEBUG` | `0` | 設為 `1` 時在狀態檔旁的 `mitosis_orchestrator_debug.log` 記錄每次 Hook 呼叫的診斷 JSON。 |
| `MITOSIS_JUDGE_URL` | 未設定 | 低信心分流決策要送往的 Jev 相容端點；未設定即停用判斷器。 |
| `MITOSIS_JUDGE_KEY` · `MITOSIS_JUDGE_MODEL` | 未設定 · `jev-latest` | 送給判斷器的 Bearer 金鑰與模型名稱。金鑰只經 https，或送往本機與私有網段主機。 |
| `MITOSIS_JUDGE_ALLOW_HTTP_KEY` | `0` | 設為 `1` 時，金鑰也可經純 http 送往其他主機。 |
| `MITOSIS_JUDGE_THRESHOLD` · `MITOSIS_JUDGE_MIN_CONFIDENCE` | `0.9` · `0.7` | 規則信心低於前者才詢問判斷器；判斷器信心低於後者視為不確定，退回 `flash`。 |
| `MITOSIS_JUDGE_TIMEOUT` | `1.5` | 等待判斷器的秒數，逾時退回 `flash`。 |
| `CODEX_MITOSIS_SCOUT_MODEL` · `CODEX_MITOSIS_WORKER_MODEL` | `gpt-6-luna` · `gpt-6.1-terra` | Codex 各階層釘定的模型。只讀環境變數（沒有 `AGY_` 形式）；無效值退回預設。 |
| `CODEX_MITOSIS_SCOUT_EFFORT` · `CODEX_MITOSIS_WORKER_EFFORT` | `low` · `medium` | Codex 各階層釘定的推理 effort；無效值退回預設。 |
| `*_MITOSIS_LOCK_TIMEOUT` | `2` | 等待每個 session 狀態鎖的秒數，逾時即放行（前綴 `CLAUDE_`、`CODEX_` 或 `AGY_`）。 |
| `MITOSIS_OTEL` | `0` | 設為 `1` 時，每個路由決策送出一個 OpenTelemetry `invoke_agent` span（需搭配下列檔案或端點）。 |
| `MITOSIS_OTEL_FILE` | 未設定 | 每行附加一個 OTLP JSON 內容到此檔案。 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` · `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` · `OTEL_EXPORTER_OTLP_HEADERS` | 未設定 | 標準 OTLP 設定。前者會附加 `/v1/traces`，第二個原樣使用，標頭格式為 `k=v,k2=v2`。 |
| `MITOSIS_OTEL_TIMEOUT` | `0.5` | 等待 OTLP 端點的秒數；所有遙測錯誤都會被吞掉。 |
| `MITOSIS_CODEX_YOLO` | `0` | 設為 `1` 時 Codex 子代理改用 `--dangerously-bypass-approvals-and-sandbox` 而非分級沙箱。 |

---

## 可觀測性

**OpenTelemetry（選用）。** 設定 `MITOSIS_OTEL=1`，並指定 `MITOSIS_OTEL_FILE` 或 OTLP 端點後，每個路由決策會產生一個符合 OpenTelemetry GenAI 慣例的 `invoke_agent {agent}` span。屬性有 `gen_ai.operation.name`、`gen_ai.provider.name`、`gen_ai.agent.name`、`gen_ai.request.model`、`gen_ai.conversation.id`，以及 `mitosis.tier`、`mitosis.rule`、`mitosis.confidence`、`mitosis.source`、`mitosis.platform`、`mitosis.effort`。span 標記的是路由決策的時間點（起訖相同），因為子代理稍後才在宿主 CLI 內執行。span 在 hook 回應送出後、狀態鎖釋放後才送出。

```bash
export MITOSIS_OTEL=1
export MITOSIS_OTEL_FILE=/tmp/mitosis-spans.jsonl                 # 與（或）：
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
```

除錯日誌（`*_MITOSIS_DEBUG=1`）記錄相同的決策，現在也包含釘定的模型、effort 與平台。

**成本報表。** `scripts/mitosis-cost-report.py` 會列出相對於全尖端模型執行的反事實重新計價（不是實測的節省），可輸出 `ccusage` 格式的 JSON，並從除錯日誌彙整路由統計（見[實際量測](./docs/cost.zh-TW.md#實際量測scriptsmitosis-cost-reportpy)）。`--fleet` 另外彙整跨 session 的委派率與未釘定支出。`scripts/mitosis-doctor.py` 檢查 hook 是否真的在跑（見上文）。

**狀態列（選用）。** 顯示每個 session 的偵察者與執行者數量，例如 `mitosis: scout 3 (1 live) | worker 2 | Opus | $1.23`。加入 `~/.claude/settings.json`：

```json
{"statusLine": {"type": "command", "command": "python3 <外掛路徑>/scripts/mitosis-statusline.py"}}
```

在 Windows 上，如果您的安裝只提供 `python` 或 `py -3`，請把 `python3` 換成對應的指令。

`MITOSIS_STATUSLINE_PREFIX` 可更改開頭標籤；發生任何問題時只會印出 `mitosis: idle`。

---

## 開發與測試

```bash
python3 -m unittest discover -s tests -v     # hook、啟動鏈、判斷器、成本報表、doctor、路由評測、打包檢查、Codex hook
python3 tests/test_routing_eval.py          # 印出路由混淆矩陣
agy plugin validate . --strict
python3 scripts/mitosis-doctor.py                   # 逐平台安裝檢查
python3 scripts/smoke-claude.py                       # Claude Code headless 實跑：驗證 hook 釘到 haiku 與 effort low（花費幾美分）
python3 scripts/mitosis-cost-report.py --last 1       # 最新一場 Claude Code session 的 token 與費用報表
```

### 程式結構

hook 引擎位於 [`scripts/mitosis_hook/`](./scripts/mitosis_hook) 套件。[`scripts/enforce-orchestrator.py`](./scripts/enforce-orchestrator.py) 仍是入口（路徑、`HANDLERS`、`main()` 不變），並重新匯出 2.0 之前定義的所有名稱，因此 hook 設定、MCP server 與以路徑匯入的使用者都不受影響。

| 模組 | 職責 |
| :--- | :--- |
| `common` | 共用常數、平台偵測、hook 結果輔助函式 |
| `models` | 層級與尖端模型邏輯、主核模型設定 |
| `report` | 子代理 REPORT FORMAT 處理 |
| `routing` | 路由規則、判斷器掛鉤、子代理分類 |
| `state` | 每個工作階段的狀態檔、鎖、路由遙測 |
| `guards` | 工作區與路徑守衛、偵察者允許清單、shell 解析 |
| `handlers` | 各 hook 模式的處理函式 |
| `platforms/claude`、`platforms/codex`、`platforms/agy` | 各平台的工具處理 |

相依順序：`common` -> `models` / `report` -> `routing` / `state` / `guards` -> `platforms` -> `handlers`。

### 單一來源（`spec/`）

給貢獻者：不要手動修改產生的檔案。`spec/models.toml`（模型、effort、價格）、`spec/report.toml`（四標頭回報合約）與 `spec/agents/*.md`（共用的代理內文）是單一來源。`python3 scripts/sync-generated.py` 會產生 Claude Code 與 Antigravity 的代理檔、Codex 的角色與 profile TOML、`rules/AGENTS.md` 與兩份 README 內的回報區塊、`.agents/skills/orchestrate/SKILL.md`（技能的逐位元組複本，Codex 外掛清單以 `skills` 欄位附帶）以及 `scripts/mitosis_generated.py`。`python3 scripts/sync-generated.py --check` 會在測試套件中執行，內容過期時即失敗。

### 評測

```bash
claude plugin eval . --trust-plugin --scaffold --runs 1 --ablation none --max-cost-usd 3 --allow-tools Bash Write Edit
```

此評測會消耗實際 token（opus 每次約 0.6 美元），在 Linux 上需要 `bubblewrap` 與 `socat`。

詳細版本更新紀錄請參閱 [CHANGELOG.md](./CHANGELOG.md)；貢獻方式見 [CONTRIBUTING.md](./CONTRIBUTING.md)，漏洞通報見 [SECURITY.md](./SECURITY.md)（英文）。

---

## 授權條款

[MIT](./LICENSE) © 2026 ivanusto
