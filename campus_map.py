"""F9 校園移動路徑規劃。

以建築物為節點、步行路線為邊建立無向圖：
- bfs_path：每條路線成本相同時，找經過最少路線的路徑。
- dijkstra_path：路線步行時間不同時，找最短步行時間的路徑。
- travel_problems：把移動時間納入課表可行性檢查（下課休息時間不夠走到下一堂課的教室即不可行）。

地圖由 save_load.load_campus_map 讀取，再以參數傳入，不使用全域變數。
"""

import heapq
from collections import deque

from data_formats import Course
import time_rules


Graph = dict[str, dict[str, int]]


def build_graph(buildings: list[str], routes: list[list]) -> tuple[Graph, list[str]]:
    """建立校園地圖。

    參數：
        buildings：建築物名稱清單
        routes：路線清單，每條為 [建築物, 建築物, 步行分鐘]，雙向通行

    回傳：
        (graph, errors)。graph 格式為 {建築物: {相鄰建築物: 步行分鐘}}，每棟建築物都有一個 key；
        errors 依路線順序列出被跳過的路線原因，沒有錯誤時是 []。

    例子：
        build_graph(["A", "B"], [["A", "B", 3]]) → ({"A": {"B": 3}, "B": {"A": 3}}, [])
        build_graph(["A"], [["A", "X", 2]]) → ({"A": {}}, ["路線的建築物不存在：A-X"])

    對應需求：F9-01、F9-02
    """
    graph: Graph = {name: {} for name in buildings}
    errors = []
    for start, goal, minutes in routes:
        name = f"{start}-{goal}"
        if start not in graph or goal not in graph:
            errors.append(f"路線的建築物不存在：{name}")
        elif start == goal:
            errors.append(f"路線起點和終點不能相同：{name}")
        elif isinstance(minutes, bool) or not isinstance(minutes, int) or minutes <= 0:
            errors.append(f"步行時間必須為正整數：{name} {minutes}")
        elif goal in graph[start]:
            errors.append(f"路線重複：{name}")
        else:
            graph[start][goal] = minutes
            graph[goal][start] = minutes
    return graph, errors


def bfs_path(graph: Graph, start: str, goal: str) -> list[str] | None:
    """以廣度優先搜尋找經過最少路線的路徑（忽略步行時間）。

    參數：
        graph：build_graph 建立的地圖
        start、goal：起點、終點建築物

    回傳：
        由起點到終點的建築物清單；起點等於終點時是 [start]；
        建築物不存在或無法到達時回傳 None。相鄰建築物依名稱順序展開，結果穩定。

    例子：
        A-B-C-D 與 A-D 直達時，bfs_path(graph, "A", "D") → ["A", "D"]

    對應需求：F9-02
    """
    if start not in graph or goal not in graph:
        return None
    previous: dict[str, str | None] = {start: None}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if current == goal:
            return _rebuild_path(previous, goal)
        for neighbor in sorted(graph[current]):
            if neighbor not in previous:
                previous[neighbor] = current
                queue.append(neighbor)
    return None


def _rebuild_path(previous: dict[str, str | None], goal: str) -> list[str]:
    path = []
    current: str | None = goal
    while current is not None:
        path.append(current)
        current = previous[current]
    return path[::-1]


def dijkstra_path(graph: Graph, start: str, goal: str) -> tuple[list[str], int] | None:
    """以 Dijkstra 演算法找步行時間最短的路徑。

    參數：
        graph：build_graph 建立的地圖（步行分鐘皆為正整數）
        start、goal：起點、終點建築物

    回傳：
        (路徑建築物清單, 總步行分鐘)；起點等於終點時是 ([start], 0)；
        建築物不存在或無法到達時回傳 None。時間相同時取建築物名稱順序較前的路徑。

    例子：
        A-B-C-D 各 1 分鐘、A-D 直達 10 分鐘時，dijkstra_path(graph, "A", "D") → (["A", "B", "C", "D"], 3)

    對應需求：F9-02
    """
    if start not in graph or goal not in graph:
        return None
    heap: list[tuple[int, list[str]]] = [(0, [start])]
    done = set()
    while heap:
        minutes, path = heapq.heappop(heap)
        current = path[-1]
        if current in done:
            continue
        if current == goal:
            return path, minutes
        done.add(current)
        for neighbor, cost in graph[current].items():
            if neighbor not in done:
                heapq.heappush(heap, (minutes + cost, path + [neighbor]))
    return None


def travel_minutes(graph: Graph, start: str, goal: str) -> int | None:
    """兩棟建築物之間的最短步行分鐘；同一棟是 0，無法到達時回傳 None。

    例子：
        travel_minutes(graph, "A", "A") → 0

    對應需求：F9-02、F9-03
    """
    result = dijkstra_path(graph, start, goal)
    return None if result is None else result[1]


def _building(db: dict, course: Course) -> str | None:
    classroom = db["classrooms"].get(course.classroom)
    return None if classroom is None else classroom.building


def travel_problems(db: dict, courses: list[Course], graph: Graph) -> list[str]:
    """檢查同一天前後相接的兩堂課，下課休息時間是否足夠走到下一堂課的教室。

    參數：
        db：系統資料（用來查教室所在建築物）
        courses：要檢查的課程（應已確認彼此不衝堂）
        graph：build_graph 建立的地圖

    回傳：
        不可行的原因清單，依星期與節次排序；全部可行時是 []。
        只比較同一天時間上相鄰的兩堂不同課程；同一門課連續上課不需移動。
        休息時間 = 後一堂開始時間 - 前一堂結束時間（相鄰節次是 10 分鐘）。
        找不到教室或建築物時，該段移動視為不可行。

    例子：
        星期一第 2 節在 A、第 3 節在 D，A 到 D 要 12 分鐘 →
        ["星期一第 2 節 C1（A）→ 第 3 節 C2（D）：休息 10 分鐘，步行需 12 分鐘"]

    對應需求：F9-03
    """
    by_day: dict[str, list[tuple[int, Course]]] = {}
    for course in courses:
        for day, periods in course.schedule.items():
            by_day.setdefault(day, []).extend((period, course) for period in periods)

    problems = []
    for day in sorted(by_day):
        slots = sorted(by_day[day], key=lambda slot: (slot[0], slot[1].course_id))
        for (period_a, course_a), (period_b, course_b) in zip(slots, slots[1:]):
            if course_a.course_id == course_b.course_id or period_a == period_b:
                continue
            problem = _move_problem(db, graph, course_a, period_a, course_b, period_b)
            if problem:
                building_a = _building(db, course_a) or "未知建築物"
                building_b = _building(db, course_b) or "未知建築物"
                problems.append(
                    f"{time_rules.slot_text(day, [period_a])} {course_a.course_id}（{building_a}）"
                    f"→ 第 {time_rules.period_to_text(period_b)} 節 {course_b.course_id}（{building_b}）：{problem}"
                )
    return problems


def _move_problem(db: dict, graph: Graph, course_a: Course, period_a: int, course_b: Course, period_b: int) -> str:
    """回傳一段移動不可行的原因；可行時回傳空字串。"""
    buildings: list[str] = []
    for course in (course_a, course_b):
        building = _building(db, course)
        if building is None:
            return f"找不到教室 {course.classroom} 的建築物"
        if building not in graph:
            return f"建築物不在校園地圖上：{building}"
        buildings.append(building)
    minutes = travel_minutes(graph, buildings[0], buildings[1])
    if minutes is None:
        return "無法步行到達"
    rest = time_rules.period_start_minutes(period_b) - time_rules.period_end_minutes(period_a)
    if minutes > rest:
        return f"休息 {rest} 分鐘，步行需 {minutes} 分鐘"
    return ""
