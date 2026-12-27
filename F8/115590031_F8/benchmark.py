"""在專案根目錄執行 python -m F8.115590031_F8.benchmark。"""
from pathlib import Path

from save_load import load_data
from .search import SearchResult, backtracking_search, exhaustive_search


SIZES = (8, 12, 16)


def make_case(size):
    """固定 LS101，取同一份清單的前 8、12 或 16 門作為候選。"""
    options = [
        "CS101", "AD101", "EC101", "CP101", "FX100", "BE101", "HI101", "KA101",
        "WH101", "KS101", "PS101", "HS101", "OS101", "FT101", "MA101", "LO101",
    ]
    if size not in SIZES:
        raise ValueError("候選數須為 8、12 或 16")
    return dict(required_ids=["LS101"], elective_ids=options[:size],
                min_credits=9, max_credits=12, blocked={"5": [1]})


def compare(db, size, timeout_seconds=5.0):
    case = make_case(size)
    full = exhaustive_search(db, **case, timeout_seconds=timeout_seconds)
    pruned = backtracking_search(db, **case, timeout_seconds=timeout_seconds)
    return full, pruned


def agreement(full: SearchResult, pruned: SearchResult) -> bool | None:
    """只比較兩份已完成的結果，逾時回傳 None。"""
    if not full.completed or not pruned.completed:
        return None
    return set(full.solutions) == set(pruned.solutions)


def format_row(size: int, method: str, result: SearchResult, match: bool | None) -> str:
    """未完成時保留耗時和已走訪節點，不把部分解數當成總數。"""
    label = {True: "一致", False: "不一致", None: "無法判定"}[match]
    state = "完成" if result.completed else "未完成（逾時）"
    count = len(result.solutions) if result.completed else "—"
    return (f"| {size} | {method} | {result.nodes} | {result.elapsed_seconds:.6f} "
            f"| {count} | {state} | {label} |")


def main(timeout_seconds=5.0):
    db = load_data(Path(__file__).resolve().parents[2] / "data")
    print("| 候選門數 | 演算法 | 節點數 | 執行秒數 | 可行解數 | 完成狀態 | 解集合 |")
    print("|---:|---|---:|---:|---:|---|---|")
    status = 0
    for size in SIZES:
        full, pruned = compare(db, size, timeout_seconds)
        match = agreement(full, pruned)
        if not match:
            status = 1
        print(format_row(size, "窮舉", full, match))
        print(format_row(size, "回溯", pruned, match))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
