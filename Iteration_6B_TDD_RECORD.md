# F11 AI 輔助測試與程式品質改善 - TDD 紀錄（Iteration 6B）

模組：`timetable.py`（F3）、`course_filter.py`（F5）、`reschedule.py`（F10），以及主選單整合
品質改善報告、AI 協作紀錄與比較表：`PDF/Group_7_Iteration_6B.md` 4.4.8、5.5～5.7

## Requirement

- 每個模組至少兩輪 AI 協作；建議必須經過測試或實驗才能採用。
- 缺陷先有會失敗的測試，再修改程式。
- 重構前後結果相同；F1～F10 可由主選單連續操作。

## Test

第 1 輪 42 案：`test_timetable` 8、`test_course_filter` 5、`test_reschedule` 6、`test_manage_students` 1、`test_data_checks` 1、`test_system_integration` 21。

選單 12 的事件 2 改為先詢問步行時間，因此同步修改 6A 的 2 個選單案例。課表選單會檢查學號，因此 `test_main` 的 1 個案例補上學生資料。

## Red

6A 版本（`01aa184`）加上新測試：收集失敗，沒有 `explain_wanted`、`check_schedule`。放入空函式後：`37 failed, 268 passed`。失敗的包含 35 個新測試和 2 個修改過的 6A 案例；另外 7 個新測試原本就會通過，用來補足沒有測到的規則。

## Green

修正後：`305 passed, 5 subtests passed`。

## Refactor

- F5 三段重複條件合併成 `_unavailable_reasons()`；3,000 組隨機條件和 6A 結果相同。
- 抽出 `data_checks.check_schedule()`、`main.ask_graph()`。
- 移除不會執行到的程式，以及 F5 模組內和 pytest 重複的驗收程式。

## 第 2 輪

| 項目 | 結果 |
|---|---|
| 必修課誤用偏好星期 | 原本 17 案都通過；補 1 案後可以抓到 |
| F10 沒有測到的規則 | 補 5 案；抓到的錯誤由 126/154 增加到 134/154 |
| 學分上限存入文字 | 新增 1 案，先 `1 failed`，修正後通過 |

## Regression Test

```powershell
python -m pytest -q
```

實際結果：`312 passed, 5 subtests passed`。

正式資料另與 6A 比對：15 位學生的課表、40 次額滿事件、5 間教室停用，結果相同；`data/` 沒有改變。
