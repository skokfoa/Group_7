# F7＋F8＋F9 整合 - TDD 紀錄（Iteration 5C）

整合模組：`best_schedule.py`、`schedule_benchmark.py`、`main.py` 選項 8 與 10
對應規格：F7、F8、F9(3)

## Requirement

| 編號 | 需求 |
|---|---|
| F7-R10 | 必修、學分、名額、禁排時段、衝堂與移動時間在同一次搜尋中檢查；回溯與窮舉的課表、分數及排序完全相同。 |
| F7-R11 | 移動時間用來提早剪枝，但不得漏掉任何可行課表。 |
| F7-R12 | 逾時須標示未完成；結果超過 10 組時顯示總數及前 10 組。 |
| F8-R06 | 以正式課程和全部限制比較兩種演算法，分別測試有無移動時間。 |
| F8-R07 | 比對完整結果；任一方逾時就無法判定。 |

## Test

先新增 `tests/test_schedule_integration.py`，共 22 案。重點如下：

- 八門課的手算案例：只有 3 組可行，分數依序為 -5、-8 + 4/3、-7。
- 正式課程 8、12、16 門，有無移動時間，兩種演算法結果相同。
- 固定種子的 200 組隨機情境，含找不到教室、無法到達、額滿及連續節次。
- 逾時、不合法參數、選單輸出。

## Red

```powershell
python -m pytest -q tests/test_schedule_integration.py
```

實際結果：收集失敗，`ModuleNotFoundError: No module named 'schedule_benchmark'`。放入只有 `SIZES` 的暫時模組後再執行：`22 failed`。

## Green

1. `best_schedule.py`：新增 `SearchReport`、`search_schedules()`，支援回溯與窮舉、時間上限及移動時間剪枝。
2. `schedule_benchmark.py`：正式課程的實驗條件、結果比對與 Markdown 報表。
3. `main.py`：選項 8 顯示節點數、耗時、完成狀態及前 10 組；選項 10 加入整合比較。

實際結果：`22 passed`。

## Refactor

- `search_best_schedules()` 改為呼叫 `search_schedules()`，介面不變。
- 不可行原因的整理抽成 `explain_travel()`，由選單與 `travel_rejections()` 共用。
- 刪除必修課無解時多餘的逾時判斷，因為此時已確定無解。

## Regression Test

```powershell
python -m pytest -q
```

實際結果：`229 passed, 5 subtests passed`。

另外執行兩項檢查（未納入自動化測試）：

- 與 Iteration 5B（`07d63df`）的 `search_best_schedules()` 比較 54 組條件，逐筆相同。
- 故意改錯程式，確認測試會失敗：

| 改錯的地方 | 測試結果 |
|---|---|
| 剪枝時忽略移動時間 | 10 failed |
| 學分下限判斷差一 | 10 failed |
| 不檢查額滿 | 2 failed |
| 只和最後一門課比較衝突 | 7 failed |
