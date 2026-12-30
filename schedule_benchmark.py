"""Iteration 5C：用正式課程比較 F7＋F8＋F9 整合後的窮舉與回溯搜尋。

在專案根目錄執行 python schedule_benchmark.py，輸出 Markdown 表格；只讀取資料，不會存檔。
"""

from statistics import median

import best_schedule
import campus_map
import save_load

SIZES = (8, 12, 16)

# 課程清單與限制沿用 115590031_F8 的實驗設計，方便和 Iteration 5A 的結果對照
ELECTIVES = [
    "CS101", "AD101", "EC101", "CP101", "FX100", "BE101", "HI101", "KA101",
    "WH101", "KS101", "PS101", "HS101", "OS101", "FT101", "MA101", "LO101",
]


def make_case(size: int) -> dict:
    """建立一組實驗條件：必修 LS101，候選取清單的前 size 門，總學分 9～12，週五第 1 節禁排。

    參數：
        size：候選課程數，8、12 或 16；其他值 raise ValueError

    回傳：
        可直接傳給 best_schedule.search_schedules 的條件

    對應需求：F8
    """
    if size not in SIZES:
        raise ValueError(f"候選課程數必須是 8、12 或 16：{size}")
    return {
        "required_ids": ["LS101"], "elective_ids": ELECTIVES[:size],
        "min_credits": 9, "max_credits": 12, "blocked": {"5": [1]},
    }


def compare(
    db: dict, size: int, graph: campus_map.Graph | None, timeout_seconds: float = 5.0,
) -> tuple[best_schedule.SearchReport, best_schedule.SearchReport]:
    """用相同條件執行一次窮舉和回溯，回傳 (窮舉結果, 回溯結果)；graph 是 None 時不檢查移動時間。"""
    case = make_case(size)
    full, pruned = (
        best_schedule.search_schedules(
            db, **case, campus_graph=graph, algorithm=algorithm, timeout_seconds=timeout_seconds,
        )
        for algorithm in ("exhaustive", "backtracking")
    )
    return full, pruned


def agreement(full: best_schedule.SearchReport, pruned: best_schedule.SearchReport) -> bool | None:
    """兩份結果的課表、分數和排序是否完全相同；任一份逾時就無法判定，回傳 None。"""
    if not full.completed or not pruned.completed:
        return None
    return full.recommendations == pruned.recommendations


def report_lines(
    db: dict, graph: campus_map.Graph, timeout_seconds: float = 5.0, repeats: int = 5,
) -> list[str]:
    """比較三種規模、有無移動時間的兩種搜尋，回傳 Markdown 表格。

    參數：
        db、graph：正式資料與校園地圖
        timeout_seconds：每次搜尋的秒數上限
        repeats：每種情況執行幾次；時間取中位數

    回傳：
        表格的每一行；db 缺少實驗用的課程時只有一行錯誤訊息

    對應需求：F8、F9-03
    """
    missing = [course_id for course_id in ["LS101"] + ELECTIVES if course_id not in db["courses"]]
    if missing:
        return ["無法比較，找不到課程：" + "、".join(missing)]

    lines = [
        "| 候選課程數 | 條件 | 演算法 | 搜尋節點數 | 時間中位數（毫秒） | 可行解數 | 狀態 | 結果比對 |",
        "|---:|---|---|---:|---:|---:|---|---|",
    ]
    for size in SIZES:
        for label, used_graph in (("不含移動時間", None), ("含移動時間", graph)):
            runs = [compare(db, size, used_graph, timeout_seconds) for _ in range(repeats)]
            matches = {agreement(full, pruned) for full, pruned in runs}
            match = "不一致" if False in matches else "無法判定" if None in matches else "一致"
            for name, reports in zip(("窮舉", "回溯"), zip(*runs)):
                done = all(report.completed for report in reports)
                milliseconds = median(report.elapsed_seconds for report in reports) * 1000
                count = len(reports[0].recommendations) if done else "—"
                lines.append(
                    f"| {size} | {label} | {name} | {reports[-1].nodes} | {milliseconds:.3f} "
                    f"| {count} | {'完成' if done else '未完成（逾時）'} | {match} |"
                )
    return lines


def main() -> None:
    """讀取 data/ 的正式資料並印出比較表。"""
    graph, errors = campus_map.build_graph(*save_load.load_campus_map("data"))
    for error in errors:
        print(f"地圖資料略過：{error}")
    print("\n".join(report_lines(save_load.load_data("data"), graph)))


if __name__ == "__main__":
    main()
