# F7 多條件最佳課表搜尋 - TDD 紀錄

負責模組：`best_schedule.py`  
對應規格：F7「多條件最佳課表搜尋」

## Requirement

給定必修課、候選選修、學分上下限、不可上課時段及偏好後，系統必須：

1. 搜尋所有可行組合；每一個結果均含所有必修課。
2. 排除衝堂、額滿、禁止時段，以及學分未落在上下限內的組合。
3. 按分數由高到低推薦課表，且可以調整權重改變推薦順序。

本組定義的分數（高者優先）為：

```
分數 = - 到校天數 × w_days
       - 空堂數 × w_gaps
       - 第 1 節課天數 × w_early
       + 相鄰上課節次對數 × w_compact
       + 偏好課程比例 × w_preferred
```

預設權重依序為 `3, 2, 3, 1, 4`。`preferences["weights"]` 可覆寫任一權重；
`preferences["preferred_courses"]` 是偏好課程代號清單。例如提高 `w_preferred` 會讓含較多偏好課程的方案上升；提高 `w_early` 會更強烈避開第 1 節課。

## Test

先新增 `tests/test_best_schedule.py`，共五個測試：

| 測試                                                           | 驗證內容                       |
| -------------------------------------------------------------- | ------------------------------ |
| `test_required_courses_are_in_every_recommendation`            | 必修課都被保留，並符合學分區間 |
| `test_search_removes_conflicts_full_courses_and_blocked_slots` | 排除衝堂、額滿、不可上課時段   |
| `test_weights_change_the_top_recommendation`                   | 早八權重使非早八方案排名第一   |
| `test_preferred_course_weight_can_outweigh_day_penalty`        | 偏好課程權重可改變第一名方案   |
| `test_impossible_required_course_returns_no_recommendation`    | 必修課額滿時沒有可行解         |

## Red

在尚未建立 F7 模組時執行：

```powershell
python -m pytest tests/test_best_schedule.py -q
```

實際結果：測試收集失敗，`ModuleNotFoundError: No module named 'best_schedule'`。這證明測試先於功能實作存在，且需求尚未被滿足。

## Green

新增 `best_schedule.py` 的最小可用搜尋流程：

1. 取得必修與候選選修課程；必修不符合必要條件即回傳空清單。
2. 列舉候選選修的所有子集合。
3. 檢查學分、衝堂、額滿與禁止時段。
4. 計算指標與分數，依分數和課程代號穩定排序。

執行相同測試後的實際結果：`5 passed in 0.11s`。

## Refactor

將原本分散於「必修課檢查」和「選修課過濾」的禁止時段判斷抽成 `_is_blocked(course, blocked_slots)`。此重構讓兩條路徑使用相同規則，避免日後其中一邊漏改；對外介面、評分公式與測試預期均未改變。

## Regression Test

重構後執行：

```powershell
python -m pytest tests/test_best_schedule.py -q
python -m pytest -q
```

實際結果：F7 模組 `5 passed`；全專案 `99 passed in 0.62s`。因此重構後既有功能及 F7 功能皆通過回歸測試。
