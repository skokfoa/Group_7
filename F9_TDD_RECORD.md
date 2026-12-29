# F9 校園移動路徑規劃 - TDD 紀錄（Iteration 5B）

負責模組：`campus_map.py`、`data/campus_map.json`；整合：`best_schedule.py`（F7）、`main.py` 選項 11
對應規格：F9「校園移動路徑規劃」

## Requirement

| 編號 | 需求 |
|---|---|
| F9-R01 | 以建築物為節點、步行路線為邊建立校園 Graph；至少 10 個建築物、15 條路線。路線雙向通行，步行時間為正整數分鐘。 |
| F9-R02 | 路線資料不合法（建築物不存在、起終點相同、步行時間非正整數、重複路線）時跳過該筆並回報原因，不中止程式。 |
| F9-R03 | 各路線成本相同時以 BFS 找經過最少路線的路徑；步行時間不同時以 Dijkstra 找最短步行時間。起點等於終點回傳只含起點的路徑；無法到達或建築物不存在回傳 `None`。 |
| F9-R04 | 將移動時間納入課表可行性：同一天時間相鄰的兩堂不同課程，若「後一堂開始 − 前一堂結束」小於最短步行時間即不可行。相鄰節次休息 10 分鐘（第 1 節 08:10～09:00，每節晚一小時）。 |
| F9-R05 | F7 `search_best_schedules` 可選擇傳入 `campus_graph`；傳入時排除移動時間不可行的課表，不傳入時結果與 Iteration 4 相同。 |

本組自訂規格（PDF 未明確規定的部分）：

- 同一門課連續數節、同一棟建築物的兩間教室，移動時間為 0。
- 教室不在 `db["classrooms"]` 或建築物不在地圖上時，視為該段移動不可行並列出原因（保守處理，避免把無法驗證的課表當成可行）。
- Dijkstra 遇到相同時間的路徑時，取建築物名稱順序較前者；BFS 依名稱順序展開相鄰建築物，使結果穩定可測試。

## Test

先新增測試，再實作功能：

| 檔案 | 測試 | 驗證內容 |
|---|---|---|
| `tests/test_campus_map.py` | `test_build_graph_is_undirected_with_walking_minutes` | 雙向邊、步行分鐘、孤立建築物 |
| | `test_build_graph_reports_and_skips_invalid_routes` | 四類錯誤路線的訊息與略過 |
| | `test_bfs_finds_path_with_fewest_routes` | BFS 選站數最少（A→D 直達） |
| | `test_bfs_same_building_unreachable_and_unknown` | 起點=終點、無法到達、建築物不存在 |
| | `test_dijkstra_finds_fastest_path_not_fewest_routes` | Dijkstra 選時間最短（A→B→C→D，3 分鐘） |
| | `test_dijkstra_same_building_unreachable_and_unknown` | 同上邊界與錯誤情況 |
| | `test_dijkstra_tie_breaks_by_building_name` | 同分路徑的穩定順序 |
| | `test_bfs_and_dijkstra_agree_when_all_routes_cost_the_same` | 成本皆為 1 時兩演算法距離一致 |
| | `test_travel_minutes` | 最短步行分鐘 |
| | `test_period_start_and_end_minutes` | 節次時間；相鄰節次休息 10 分鐘 |
| | `test_back_to_back_courses_too_far_apart_are_infeasible` | 休息 10 分鐘、步行 12 分鐘 → 不可行 |
| | `test_close_buildings_same_building_and_long_break_are_feasible` | 同棟、近距離、中間空堂皆可行 |
| | `test_same_course_consecutive_periods_need_no_travel` | 同一門課連續上課不檢查 |
| | `test_unreachable_or_unknown_building_is_reported` | 無法到達、找不到教室 |
| | `test_campus_map_data_meets_size_requirement_and_covers_classrooms` | 正式資料 ≥10 節點、≥15 路線、全連通、涵蓋所有教室建築物 |
| | `test_load_campus_map_skips_broken_records` | 單筆格式錯誤不影響其他資料 |
| | `test_load_campus_map_missing_file_is_empty` | 檔案不存在 |
| `tests/test_best_schedule.py` | `test_campus_graph_removes_schedules_that_cannot_walk_in_time` | F7 傳入地圖後排除步行 15 分鐘的課表 |
| | `test_campus_graph_allows_short_walk` | 步行 10 分鐘（恰等於休息時間）仍可行 |
| `tests/test_main.py` | `test_main_routes_campus_route_menu` | 主選單 11 路由 |
| | `test_campus_route_menu_prints_bfs_and_dijkstra` | 同時顯示 BFS 與 Dijkstra 結果 |
| | `test_campus_route_menu_reports_unreachable` | 找不到路徑的訊息 |

## Red

尚未建立 `campus_map.py` 時執行：

```powershell
python -m pytest -q tests/test_campus_map.py tests/test_best_schedule.py tests/test_main.py
```

實際結果：`tests/test_campus_map.py` 收集失敗，`ModuleNotFoundError: No module named 'campus_map'`。
另外單獨執行 `tests/test_best_schedule.py tests/test_main.py`：`5 failed, 14 passed`（F7 不接受 `campus_graph`、主選單沒有選項 11）。

## Green

1. `time_rules.py`：新增 `period_start_minutes()`、`period_end_minutes()`。
2. `data/campus_map.json`：11 棟建築物、16 條步行路線（2～9 分鐘）。
3. `save_load.py`：新增 `load_campus_map()`，略過格式錯誤的單筆資料。
4. `campus_map.py`：`build_graph()`、`bfs_path()`、`dijkstra_path()`、`travel_minutes()`、`travel_problems()`。
5. `best_schedule.py`：`search_best_schedules(..., campus_graph=None)`，在學分與衝堂檢查後再檢查移動時間。
6. `main.py`：選項 11「F9 校園路徑規劃」；F7 選單新增「是否檢查教室間步行時間」。

執行全部測試：`143 passed`（2026-12-21 第一輪）。

## Refactor

`manage_activities.activity_schedule()` 原本自行計算節次時間 `(period + 7) * 60 + 10`，與 F9 的節次時間重複。改為呼叫 `time_rules.period_start_minutes()`／`period_end_minutes()`，讓 F4 活動時段與 F9 移動時間共用同一套時間規則；對外介面不變。

## Regression Test

```powershell
python -m pytest -q
python -m pytest -q F8/test_search_comparison.py
```

實際結果：全專案 `143 passed`（Iteration 5 為 121，新增 22 個 F9 相關測試）；F8 `6 passed`。

正式資料執行範例（`python main.py` → 11，大門 → 淨善宮）：

```text
BFS 最少路線：大門 → A教大樓 → 群玉閣 → 天守閣 → 淨善宮（4 段路線）
Dijkstra 最短時間：大門 → 行政大樓 → 圖書館 → 群玉閣 → 天守閣 → 淨善宮（20 分鐘）
```

BFS 只看路線段數（4 段，但要 5+6+7+4 = 22 分鐘），Dijkstra 看步行時間（5 段，20 分鐘），兩者結果不同，說明路線成本不同時須使用 Dijkstra。

---

# 第二輪 TDD：標示移動時間不可行的課表（2026-12-29）

## Requirement

| 編號 | 需求 |
|---|---|
| F9-R06 | 選項 8 開啟步行檢查時，須列出只因移動時間不足而不可行的課表及每段原因；衝堂、額滿等其他原因不列入。地圖有錯誤路線時顯示略過原因。不檢查步行時間時輸出不變。 |

原因：作業 F9(3) 要求「將此安排標示為不可行」，第一輪只把課表排除，使用者看不到原因。

## Test

| 檔案 | 測試 | 驗證內容 |
|---|---|---|
| `tests/test_best_schedule.py` | `test_travel_rejections_list_infeasible_schedules_with_reasons` | 步行 15 分鐘的課表與原因 |
| | `test_travel_rejections_empty_when_every_walk_fits` | 步行恰 10 分鐘時沒有不可行課表 |
| `tests/test_main.py` | `test_best_schedule_menu_marks_schedule_infeasible_with_reason` | 選單顯示不可行課表與原因 |
| | `test_best_schedule_menu_reports_skipped_map_routes` | 選單顯示略過的錯誤路線 |
| | `test_best_schedule_menu_without_travel_check_is_unchanged` | 不檢查時輸出不變（回歸測試，實作前即通過） |

## Red

```powershell
python -m pytest -q tests/test_best_schedule.py tests/test_main.py
```

實際結果：`4 failed, 20 passed`。選單的 2 案因缺少輸出而失敗；`travel_rejections` 的 2 案因函式尚未建立而失敗（當時測試檔也漏了 `import best_schedule`，於 Green 時補上）。

## Green

1. `best_schedule.py`：新增 `travel_rejections()`，以 F7 搜尋結果逐一呼叫 `campus_map.travel_problems()`。
2. `main.py`：選項 8 顯示略過的路線、不可行課表及原因。

正式資料執行範例（選項 8，必修 AD101 LS101，檢查步行時間選 y）：

```text
沒有符合所有必要條件的課表
因移動時間不可行的課表：1 組
不可行：AD101 LS101
  - 星期一第 2 節 AD101（天守閣）→ 第 3 節 LS101（A教大樓）：休息 10 分鐘，步行需 12 分鐘
```

## Refactor

合併各組員的 F8 後，`F8/F8_48/F8.py` 與 `F8` 資料夾同名，從根目錄執行 `python -m pytest` 會在 `tests/test_main.py` 中斷（`cannot import name 'F8_23' from 'F8'`）。新增 `F8/__init__.py`、`conftest.py`，在 `pytest.ini` 設定 `pythonpath`，並將 `F8/F8_48/test_F8.py` 的匯入改為 `from F8.F8_48.F8 import ...`；測試內容不變。

## Regression Test

實際結果：全專案 `180 passed`（`tests/` 142、`F8/test_search_comparison.py` 6、`F8/F8_48` 12、`F8/115590031_F8` 20）。
