# 跨模組資料規則 - TDD 紀錄（Final Iteration）

模組：`manage_courses.py`、`manage_classrooms.py`、`manage_students.py`、`manage_activities.py`、`data_checks.py`、`save_load.py`、`main.py`
規格與測試案例：`PDF/Group_7_Final_Iteration.md` 2.3.6、5.1

## Requirement

新增或修改資料後，全部資料仍須符合 F1～F4 的規則；不符合時拒絕，資料不變，並一次列出所有原因（FI-R01～R09）。

## Test

先在 6B 副本上操作 12 種可疑情況，確認哪些會被接受，再寫成 39 個測試。

## Red

6B 程式加上新測試：`30 failed, 321 passed`。失敗的都是新測試，另外 9 個是原本就正確的邊界情況。

## Green

1. 修正 F1、F4 與主選單：`4 failed, 347 passed`，剩下的都和正式資料有關。
2. 新增教室 DN101 與 8 項活動：`351 passed, 5 subtests passed`。

## Refactor

- 教室占用檢查由 `reschedule.py` 移到 `manage_courses.py`，F1 與 F10 共用。
- 補上 F1 條件查詢的測試後重構 `search_courses()`；3,000 組隨機條件，前後結果相同。
- 活動顯示抽成 `print_activity()`；移除 8 處不會執行的 `raise NotImplementedError`。

## 第 2 輪

依改錯程式與隨機連續操作的結果再補 23 個測試，其中 3 個在 6B 版本失敗，其餘用來補足沒有測到的規則。

| 模組 | 抓到的錯誤（6B） | 抓到的錯誤（Final） |
|---|---:|---:|
| `manage_courses.py` | 19/27 | 47/47 |
| `manage_activities.py` | 45/56 | 58/64 |
| `manage_classrooms.py` | 2/9 | 11/11 |
| `manage_students.py` | 5/9 | 8/8 |

## 第 3 輪：名稱不可空白（IF-12）

新增 5 個測試：課程名稱、姓名、活動名稱空白時拒絕（3 個）、由選單新增空白課名、載入以前存過的空白名稱。

1. Red：`4 failed, 375 passed`；通過的 1 個新測試用來確認舊資料仍可載入。
2. 只加入規則：`5 failed, 374 passed`，舊資料被跳過，「找合適教室」選單也被擋下。
3. Green：載入時保留空白名稱，選單略過這項檢查：`379 passed, 5 subtests passed`。

## Regression Test

```powershell
python -m pytest -q
```

實際結果：`379 passed, 5 subtests passed`。

- 用同一份 6B 資料比對 6B（`0ee2096`）與 Final 的輸出：1,365 筆全部相同。
- 隨機連續操作 120,000 次，接受 41,574 次，沒有違反規則。
