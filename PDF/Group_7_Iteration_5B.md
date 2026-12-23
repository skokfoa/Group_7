# Group 7 Iteration 5B（第 12 週）— F9 校園移動路徑規劃

> 標示「（待填）」的欄位須由團隊依實際情況填寫（負責成員、Code Review、會議照片等），不可由 AI 代填。

## 1. 本週系統版本

系統 v1.2（F7＋F8＋F9 整合版），執行 `python main.py`。

- 主選單 `11 F9 校園路徑規劃`：輸入起點、終點建築物，同時顯示 BFS（最少路線）與 Dijkstra（最短步行時間）結果。
- 主選單 `8 最佳課表`：新增「是否檢查教室間步行時間（y/N）」，選 y 時 F7 會排除走不到下一堂課教室的課表。
- 主選單 `10 F8 搜尋演算法比較`：不變。

## 2. 功能完成表

| 測試通過 | 已完成 | 開發中 | 未開始 |
|---|---|---|---|
| F1～F9（全專案 pytest 143/143；F8 unittest 6/6） | F1～F9 | — | F10、F11 |

## 3. 需求／設計修改紀錄

| 項目 | 修改內容 | 原因 |
|---|---|---|
| 新增資料 | `data/campus_map.json`：11 棟建築物、16 條雙向步行路線（2～9 分鐘） | F9 要求 ≥10 節點、≥15 路線；路線時間不同，須用 Dijkstra |
| 新增模組 | `campus_map.py`：`build_graph`、`bfs_path`、`dijkstra_path`、`travel_minutes`、`travel_problems` | F9 |
| 介面修改 | `best_schedule.search_best_schedules(..., campus_graph=None)` | 將移動時間整合至 F7；預設 `None`，既有呼叫行為不變 |
| 介面新增 | `save_load.load_campus_map(data_dir) -> (buildings, routes)` | 讀寫檔案集中在 `save_load.py`；單筆錯誤不影響其他資料 |
| 介面新增 | `time_rules.period_start_minutes()`／`period_end_minutes()` | F4 活動時段與 F9 移動時間共用同一套節次時間 |
| 規格訂定 | 同一天時間相鄰兩堂不同課程：休息時間 = 後一堂開始 − 前一堂結束（相鄰節次 10 分鐘）；最短步行時間 > 休息時間即不可行 | PDF F9(3) 範例：休息 10 分鐘、步行 15 分鐘應標示不可行 |
| 規格訂定 | 找不到教室或建築物不在地圖上時，該段移動視為不可行並列出原因 | 無法驗證的課表不當作可行 |

## 4. 自動化測試與結果

執行 `python -m pytest -q`（2026-12-21）：**143 passed**（Iteration 5 為 121，本週新增 22 個）。
執行 `python -m pytest -q F8/test_search_comparison.py`：**6 passed**。HTML 報告：`test-report.html`。

| 編號 | 類型 | 測試情境 | 預期結果 |
|---|---|---|---|
| TC-F9-01 | 正常 | 建立 A-B-C-D 與 A-D 地圖 | 雙向邊與步行分鐘正確 |
| TC-F9-02 | 錯誤 | 路線含不存在建築物、起終點相同、0 分鐘、重複、非整數 | 略過並依序列出 5 個原因 |
| TC-F9-03 | 正常 | BFS A→D | `A → D`（最少路線） |
| TC-F9-04 | 正常 | Dijkstra A→D | `A → B → C → D`，3 分鐘（最短時間） |
| TC-F9-05 | 邊界 | 起點=終點 | BFS `[A]`；Dijkstra `([A], 0)` |
| TC-F9-06 | 錯誤 | 無法到達／建築物不存在 | 回傳 `None` |
| TC-F9-07 | 邊界 | 兩條同時間路徑 | 依建築物名稱穩定選擇 |
| TC-F9-08 | 正常 | 所有路線成本相同 | BFS 段數 = Dijkstra 距離 |
| TC-F9-09 | 衝突 | 休息 10 分鐘、步行 12 分鐘 | 不可行並列出原因 |
| TC-F9-10 | 邊界 | 同棟、步行 1 分鐘、中間空一節（休息 70 分鐘） | 可行 |
| TC-F9-11 | 邊界 | 同一門課連續三節 | 不需移動 |
| TC-F9-12 | 錯誤 | 無法到達的建築物、找不到教室 | 分別列出原因 |
| TC-F9-13 | 正常 | 正式地圖資料 | ≥10 節點、≥15 路線、全連通、涵蓋所有教室建築物 |
| TC-F9-14 | 錯誤 | 地圖檔有格式錯誤的單筆資料／檔案不存在 | 略過該筆／回傳空地圖，不中止 |
| TC-F9-15 | 衝突 | F7 傳入地圖，步行 15 分鐘 | 排除該課表 |
| TC-F9-16 | 邊界 | F7 傳入地圖，步行恰 10 分鐘 | 仍可行 |
| TC-F9-17～19 | 整合 | 主選單 11 路由、顯示 BFS/Dijkstra、找不到路徑 | 輸出正確訊息 |

## 5. TDD 紀錄

完整紀錄見 `F9_TDD_RECORD.md`。摘要：

| 階段 | 做法 | 結果 |
|---|---|---|
| Requirement | 定義 F9-R01～R05（Graph、錯誤路線、BFS/Dijkstra、移動時間可行性、F7 整合） | — |
| Test | 先新增 `tests/test_campus_map.py` 17 個、F7 2 個、主選單 3 個測試 | — |
| Red | 執行新測試 | `ModuleNotFoundError: No module named 'campus_map'`；F7/主選單 5 failed |
| Green | 實作 `campus_map.py`、地圖資料、`load_campus_map`、F7 `campus_graph`、主選單 11 | 143 passed |
| Refactor | F4 `activity_schedule` 改用 `time_rules` 共用節次時間 | 介面不變 |
| Regression | 全專案 pytest、F8 unittest | 143 passed；6 passed |

## 6. Git 紀錄

（待填：本週 commit hash、Merge 及負責成員）

## 7. Code Review 紀錄

（待填：至少一項功能由非原開發者 Review，例如由成員 C 檢視 `campus_map.travel_problems` 與 F7 的整合）

## 8. 問題與缺陷紀錄

| 缺陷編號 | 描述 | 處理方式 | 狀態 |
|---|---|---|---|
| I5B-01 | `data/courses.json` 的 AS101、EC101 使用教室 `DN101`，但 `data/classrooms.json` 沒有 `DN101`，無法得知其所在建築物 | F9 檢查時列出「找不到教室 DN101 的建築物」並視為不可行；資料本身未修改 | 未解決，待團隊決定新增 DN101 教室或修改課程教室 |
| I5B-02 | F4 與 F9 各自計算節次時間，日後修改容易不一致 | 抽出 `time_rules.period_start_minutes/period_end_minutes` | 已解決 |

## 9. Iteration Review

- 完成：校園 Graph（11 節點、16 路線）、BFS 與 Dijkstra、移動時間可行性檢查，並整合至 F7 與主選單；22 個新測試，全專案 143/143 通過。
- 未完成：F8 仍使用合成資料，尚未使用移動時間限制；F10、F11 未開始。
- 遇到的問題：PDF 未規定移動時間如何與節次對應，團隊自訂「相鄰節次休息 10 分鐘」並以測試固定；正式資料有教室 DN101 缺漏（I5B-01）。
- 下一 Iteration（5C）改善：F7＋F8＋F9 完整整合（F8 改用正式課程與移動時間限制）、回歸測試及效能比較報告 v1。

## 附錄：團體討論照片

（待填）
