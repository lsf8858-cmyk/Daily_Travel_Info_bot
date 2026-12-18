# Daily_Travel_Info_bot 每日旅遊小情報

每天推播 1 則 LINE Flex 輪播卡片：封面 + 4 張旅遊情報卡，國家依週輪播表輪替。

| 星期 | 國家 | 主打 |
|---|---|---|
| 一 | 日本 | 美食／超商新品 |
| 二 | 韓國 | 咖啡廳／藥妝伴手禮 |
| 三 | 澳洲 | 自然奇景／超市必買 |
| 四 | 泰國／越南 | 夜市小吃／渡假景點 |
| 五 | 香港／新加坡 | 週末快閃／在地文化 |
| 六 | 中國 | 壯麗風景／特色料理 |
| 日 | 跨國特輯 | 旅遊冷知識（題庫 + 新聞） |

## 運作流程
```
cron-job.org（每天定時）→ GitHub Actions workflow_dispatch
  → 依星期幾讀 config/schedule.yaml
  → Google News RSS 抓關鍵字新聞（排除社會、天災等新聞、去除已推過的）
  → （選用）Gemini 挑出最有趣的 4 則並改寫成小卡文字
  → 組 Flex carousel（1 則訊息）→ LINE push
  → 把已推過的紀錄寫回 data/history.json
```

## 檔案結構
```
.github/workflows/daily_travel.yml   排程與執行
bot/main.py        主程式
bot/sources.py     Google News RSS 抓取
bot/summarize.py   （選用）Gemini 挑稿改寫
bot/flex.py        Flex Message 版面
config/schedule.yaml  週輪播表、關鍵字（改內容主要改這裡）
data/trivia.yaml   週日冷知識題庫（verified: true 才會推）
data/history.json  已推紀錄（自動更新）
images/<國家>/      封面圖庫，每日輪播；沒放圖就只顯示色塊封面
```

## 設定 Secrets（Settings → Secrets and variables → Actions）
| 名稱 | 說明 |
|---|---|
| `LINE_CHANNEL_ACCESS_TOKEN` | LINE Developers → Messaging API 的 Channel access token |
| `LINE_TO` | 推給自己填 userId（U 開頭）；推給群組填 groupId（C 開頭） |
| `GEMINI_API_KEY` | 選填。沒填就直接用新聞原標題 |

## 測試
Actions → Daily Travel Info → Run workflow → `dry_run` 填 `1`、`force_weekday` 填 `0`～`6`。
預覽結果在該次執行的 **Summary** 頁面（不用下載 artifact、也不用開 raw log）。

## 定時觸發（cron-job.org）
- URL：`https://api.github.com/repos/<帳號>/Daily_Travel_Info_bot/actions/workflows/daily_travel.yml/dispatches`
- Method：POST
- Headers：`Authorization: Bearer <GitHub fine-grained token，Actions: Read and write>`、`Accept: application/vnd.github+json`
- Body：`{"ref":"main"}`
