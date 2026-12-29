
import time

def has_conflict(courses, selected):
    occupied = set()

    for i in selected:
        if occupied & courses[i]["schedule"]:
            return True

        occupied |= courses[i]["schedule"]

    return False
def brute_force(courses, min_credit, max_credit):
    course_ids = list(courses.keys())
    solutions = []
    nodes = 0

    def search(index, selected):
        nonlocal nodes
        nodes += 1

        # 遞迴終止條件
        if index == len(courses):

            # 計算總學分
            total_credit = sum(courses[i]["credit"] for i in selected)

            # 檢查學分限制
            if not (min_credit <= total_credit <= max_credit):
                return

            # 檢查衝堂
            if has_conflict(courses, selected):
                return

            # 儲存合法組合
            solutions.append(selected.copy())
            return

        # 選擇目前課程
        selected.append(course_ids[index])
        search(index + 1, selected)

        # 撤銷選擇
        selected.pop()

        # 不選擇目前課程
        search(index + 1, selected)

    # 記錄執行時間
    start = time.perf_counter()
    search(0, [])
    end = time.perf_counter()

    elapsed_time = end - start

    return {
        "solutions": solutions,
        "nodes": nodes,
        "elapsed_time": elapsed_time,
        "solution_count": len(solutions)
    }




def backtracking(courses, min_credit, max_credit):
    course_ids = list(courses.keys())
    solutions = []
    nodes = 0
    n = len(courses)

    start = time.perf_counter()

    # NEW：建立後綴和
    suffix = [0] * (n + 1)

    for i in range(n - 1, -1, -1):
        suffix[i] = courses[course_ids[i]]["credit"] + suffix[i + 1]

    def search(index, selected, total_credit, occupied):
        nonlocal nodes
        nodes += 1

        # 剪枝一：學分超過上限
        if total_credit > max_credit:
            return

        # NEW：剪枝二：剩餘學分不足
        if total_credit + suffix[index] < min_credit:
            return

        # 遞迴終止條件
        if index == n:
            if total_credit >= min_credit:
                solutions.append(selected.copy())
            return

        # 取得目前課程資料
        course_id = course_ids[index]
        credit = courses[course_id]["credit"]
        schedule = courses[course_id]["schedule"]

        # 剪枝三：課程衝堂
        if not (schedule & occupied):
            selected.append(course_id)

            search(
                index + 1,
                selected,
                total_credit + credit,
                occupied | schedule
            )

            selected.pop()

        # 不選擇目前課程
        search(index + 1, selected, total_credit, occupied)

    # 啟動遞迴
    search(0, [], 0, set())

    end = time.perf_counter()
    elapsed_time = end - start

    return {
        "solutions": solutions,
        "nodes": nodes,
        "elapsed_time": elapsed_time,
        "solution_count": len(solutions)
    }
