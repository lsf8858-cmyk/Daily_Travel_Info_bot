# Daily_Travel_Info_bot 每日旅遊小情報

每天推播 1 則 LINE Flex 輪播卡片（「登機證／旅行手帳」風格），共 7 張：

1. 封面登機證（TPE ✈ 目的地）
2. 小知識 ×3：取材自中文維基百科，直接寫成文字小故事＋分類小插圖
3. 當地新聞 ×5（Google News 該國／英文版）
4. 台灣媒體報導 ×10（5 則 1 張，共 2 張）

新聞會優先挑美食、景點相關（`config/schedule.yaml` 的 `priority_words`）。

| 星期 | 國家 | 主打 | 航線 |
|---|---|---|---|
| 一 | 日本 | 美食／超商新品 | TPE→NRT |
| 二 | 韓國 | 咖啡廳／藥妝伴手禮 | TPE→ICN |
| 三 | 澳洲 | 自然奇景／超市必買 | TPE→SYD |
| 四 | 泰國／越南 | 夜市小吃／渡假景點 | TPE→BKK |
| 五 | 香港／新加坡 | 週末快閃／在地文化 | TPE→HKG |
| 六 | 中國 | 壯麗風景／特色料理 | TPE→PVG |
| 日 | 德國 | 啤酒香腸／城堡小鎮 | TPE→FRA |

## 檔案結構
```
.github/workflows/daily_travel.yml   排程與執行
bot/main.py          主程式（抓稿、排序、去重、推播）
bot/sources.py       Google News RSS、維基百科
bot/summarize.py     （選用）Gemini：新聞挑稿翻譯、小知識改寫成小故事
bot/flex.py          Flex 版面
config/schedule.yaml 週輪播表、關鍵字、小知識條目（改內容主要改這裡）
data/history.json    已推紀錄（自動更新，小知識不會重複）
images/icons/        小知識分類插圖：美食、節慶、自然、歷史、文化、default（可換成自己畫的，檔名相同即可）
images/<國家>/        封面圖庫，每日輪播（空的就不顯示封面圖）
```

## Secrets（Settings → Secrets and variables → Actions）
| 名稱 | 說明 |
|---|---|
| `LINE_CHANNEL_ACCESS_TOKEN` | Channel access token |
| `LINE_TO` | userId（U 開頭）或 groupId（C 開頭） |
| `GEMINI_API_KEY` | 選填但建議：當地新聞翻成中文、小知識改寫成小故事 |

沒有 Gemini 時：當地新聞顯示英文原標題；小知識顯示維基百科前幾句節錄。

## 測試
Actions → Run workflow → `dry_run`=`1`、`force_weekday`=`0`～`6`。
結果看該次執行的 Summary；「⚠️ 訊息」會列出抓不到的維基條目或分類，到 `schedule.yaml` 修改即可。
Flex JSON 可貼到 LINE Flex Message Simulator 預覽。

## 注意
- 插圖、封面用 raw.githubusercontent.com 網址提供給 LINE，repo 需為 Public。
- 小知識內容來自維基百科（CC BY-SA），卡片底部已標註來源。
