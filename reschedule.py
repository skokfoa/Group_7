"""F10 動態事件與課表重新規劃。

模擬四種事件：課程額滿、教師更改上課時間、教室臨時停用、新增必須參加的活動。
事件只套用在 db 的副本上，不修改傳入的 db，也不讀寫檔案。

前三個「學生課表」事件先產生事件後的 db，再交給 replan 重新檢查並找替代課表；
教室停用不影響上課時間，由 close_classroom 重新安排教室。
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import combinations
from time import perf_counter

from data_formats import Activity, Course, Enrollment, Signup
import best_schedule
import campus_map
import data_checks
import enroll
import manage_activities
import manage_courses
import time_rules


@dataclass(frozen=True)
class EventResult:
    """事件套用後的 db 副本；errors 不是空的代表事件不成立，notes 是需要告訴使用者的影響。"""

    db: dict
    errors: list[str]
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Conditions:
    """重新規劃的條件。

    min_credits 是 None 時使用原課表的學分；required_ids 是不可放棄的課程；
    blocked、preferences、campus_graph 的意義和 F7 相同；limit 是最多列出幾組方案。
    """

    min_credits: int | None = None
    required_ids: tuple[str, ...] = ()
    blocked: dict[str, list[int]] = field(default_factory=dict)
    preferences: dict | None = None
    campus_graph: campus_map.Graph | None = None
    timeout_seconds: float = 5.0
    limit: int = 5


@dataclass(frozen=True)
class Alternative:
    """一組替代課表，以及和原課表相比保留、放棄、新增的課程代號。"""

    courses: tuple[Course, ...]
    kept: tuple[str, ...]
    dropped: tuple[str, ...]
    added: tuple[str, ...]
    credits: int
    score: float


@dataclass(frozen=True)
class ReplanResult:
    """problems 是原課表在事件後的問題；reasons 是找不到方案的原因；completed 為 False 代表逾時。"""

    errors: list[str]
    problems: list[str]
    alternatives: list[Alternative]
    reasons: list[str]
    completed: bool


@dataclass(frozen=True)
class RoomMove:
    """一門課程或一項活動換教室。"""

    kind: str  # "課程" 或 "活動"
    item_id: str
    old_room: str
    new_room: str


@dataclass(frozen=True)
class RoomPlan:
    """一組完整的教室安排。"""

    moves: tuple[RoomMove, ...]


@dataclass(frozen=True)
class RoomResult:
    """教室停用的結果；affected 是需要換教室的課程與活動，reasons 是無法安排的原因。"""

    errors: list[str]
    affected: list[str]
    plans: list[RoomPlan]
    reasons: list[str]
    completed: bool


class _Timeout(Exception):
    """搜尋超過時間上限。"""


def _copy_db(db: dict) -> dict:
    """複製 db 的每個清單和字典；資料物件不複製，要修改時用 replace 產生新的。"""
    return {key: value.copy() for key, value in db.items()}


def _label(course: Course) -> str:
    return f"{course.course_id} {course.course_name}"


def _clash_text(first: Course, second: Course) -> list[str]:
    conflicts = time_rules.find_conflicts(first.schedule, second.schedule)
    return [
        f"衝堂：{time_rules.slot_text(day, periods)}，{_label(first)} 和 {_label(second)}"
        for day, periods in conflicts.items()
    ]


def _activity_slots(activity: Activity) -> dict[str, list[int]]:
    return manage_activities.activity_schedule(activity.date, activity.start_time, activity.end_time)


# ---- 事件

def course_becomes_full(db: dict, student_id: str, course_id: str) -> EventResult:
    """事件 1：學生課表中的課程被其他學生選滿，這位學生沒有名額。

    參數：
        db：全部資料，不會被修改
        student_id：學號
        course_id：學生課表中的課程

    回傳：
        EventResult；副本中以「其他學生」補滿剩下的名額。
        找不到學生、課程，或學生沒有選這門課時回傳錯誤

    對應需求：F10-01
    """
    errors = []
    if student_id not in db["students"]:
        errors.append(f"找不到學生：{student_id}")
    if course_id not in db["courses"]:
        errors.append(f"找不到課程：{course_id}")
    if not errors and Enrollment(student_id, course_id) not in db["enrollments"]:
        errors.append(f"沒有這筆選課紀錄：{student_id} {course_id}")
    if errors:
        return EventResult(db, errors)
    after = _copy_db(db)
    others = manage_courses.count_enrolled(db, course_id) - 1
    free = db["courses"][course_id].students_limit - others
    after["enrollments"] += [Enrollment("其他學生", course_id)] * free
    return EventResult(after, [])


def teacher_changes_time(db: dict, course_id: str, schedule: dict[str, list[int]]) -> EventResult:
    """事件 2：教師更改一門課的上課時間；教室不變。

    參數：
        db：全部資料，不會被修改
        course_id：課程代號
        schedule：新的上課時段 {星期: [節次]}

    回傳：
        EventResult。課程不存在、時段不合法，或原教室在新時段已被占用時回傳錯誤

    對應需求：F10-01
    """
    if course_id not in db["courses"]:
        return EventResult(db, [f"找不到課程：{course_id}"])
    course = replace(db["courses"][course_id], schedule=schedule)
    # 教室不存在是原本資料的問題（例如 DN101），不是這次改時間造成的
    errors = [error for error in data_checks.check_course(db, course, False) if not error.startswith("找不到教室")]
    errors = errors or _occupied(db, course, course.classroom)
    if errors:
        return EventResult(db, errors)
    after = _copy_db(db)
    after["courses"][course_id] = course
    return EventResult(after, [])


def add_required_activity(db: dict, student_id: str, activity: Activity) -> EventResult:
    """事件 4：學生新增一項必須參加的活動。

    參數：
        db：全部資料，不會被修改
        student_id：學號
        activity：已存在的活動，或一項新活動

    回傳：
        EventResult；副本中學生已報名這項活動。同一天時段重疊的舊報名會取消並列在 notes。
        學生不存在、活動資料不合法、場地不能用、已報名過或活動額滿時回傳錯誤

    對應需求：F10-01
    """
    if student_id not in db["students"]:
        return EventResult(db, [f"找不到學生：{student_id}"])
    activity_id = activity.activity_id
    if db["activities"].get(activity_id) != activity:
        errors = data_checks.check_activity(db, activity, True)
        errors = errors or manage_activities.classroom_problems(db, activity, activity.classroom)
        if errors:
            return EventResult(db, errors)
    if Signup(student_id, activity_id) in db["signups"]:
        return EventResult(db, [f"已報名這項活動：{activity_id}"])
    count = manage_activities.count_signups(db, activity_id)
    if count >= activity.people_limit:
        return EventResult(db, [f"活動已額滿：{count}/{activity.people_limit}"])

    after = _copy_db(db)
    after["activities"][activity_id] = activity
    notes = []
    for other in manage_activities.signed_up_activities(db, student_id):
        if other.date != activity.date:
            continue
        for day, periods in time_rules.find_conflicts(_activity_slots(activity), _activity_slots(other)).items():
            after["signups"].remove(Signup(student_id, other.activity_id))
            slot = time_rules.slot_text(day, periods)
            notes.append(f"必須取消報名：{other.activity_id} {other.activity_name}（{slot}和 {activity_id} 重疊）")
    after["signups"].append(Signup(student_id, activity_id))
    return EventResult(after, [], notes)


# ---- 重新檢查課表

def _course_problems(others: dict, course: Course, activities: list[Activity], blocked: dict) -> list[str]:
    """檢查一門課本身能不能選。others 是不含這位學生選課紀錄的 db。"""
    problems = []
    count = manage_courses.count_enrolled(others, course.course_id)
    if count >= course.students_limit:
        problems.append(f"課程已額滿：{count}/{course.students_limit}")
    for activity in activities:
        for day, periods in time_rules.find_conflicts(course.schedule, _activity_slots(activity)).items():
            problems.append(
                f"衝堂：{time_rules.slot_text(day, periods)}，已報名活動 {activity.activity_id} {activity.activity_name}"
            )
    for day, periods in time_rules.find_conflicts(course.schedule, blocked).items():
        problems.append(f"不可上課時段：{time_rules.slot_text(day, periods)}")
    return problems


def _pair_problems(db: dict, first: Course, second: Course, graph: campus_map.Graph | None) -> list[str]:
    """檢查兩門課能不能一起選：先看衝堂，再看移動時間。"""
    problems = _clash_text(first, second)
    if not problems and graph is not None:
        problems = [f"移動時間不足：{text}" for text in campus_map.travel_problems(db, [first, second], graph)]
    return problems


def _without_student(db: dict, student_id: str) -> dict:
    """移除這位學生的選課紀錄，計算名額時才不會把自己算進去。"""
    return db | {"enrollments": [item for item in db["enrollments"] if item.student_id != student_id]}


def affected_students(
    db: dict, course_id: str, campus_graph: campus_map.Graph | None = None,
) -> dict[str, list[str]]:
    """課程改時間後，列出課表因此不可行的學生：和其他已選課程或已報名活動衝堂，或來不及走到。

    只檢查和這門課有關的問題；學生課表原本就有的其他問題不是這次事件造成的，不列入。

    參數：
        db：事件後的 db
        course_id：改時間的課程
        campus_graph：校園地圖；沒給時不檢查移動時間

    回傳：
        {學號: 原因清單}，依學號排序；沒有人受影響時是 {}

    對應需求：F10-02
    """
    changed = db["courses"][course_id]
    result = {}
    for student_id in sorted(item.student_id for item in db["enrollments"] if item.course_id == course_id):
        if student_id not in db["students"]:
            continue
        problems = []
        for other in enroll.enrolled_courses(db, student_id):
            if other.course_id != course_id:
                first, second = sorted((changed, other), key=lambda course: course.course_id)
                problems += _pair_problems(db, first, second, campus_graph)
        activities = manage_activities.signed_up_activities(db, student_id)
        problems += _course_problems(db | {"enrollments": []}, changed, activities, {})
        if problems:
            result[student_id] = problems
    return result


# ---- 重新規劃學生課表

def replan(db: dict, student_id: str, conditions: Conditions) -> ReplanResult:
    """事件後重新檢查學生的課表，並找出盡量保留原課程的替代方案。

    參數：
        db：事件後的 db，不會被修改
        student_id：學號
        conditions：重新規劃的條件

    回傳：
        ReplanResult。原課表仍可行時，唯一的方案就是原課表。
        方案依序比較：放棄的原課程較少、新增的課程較少、F7 偏好分數較高、課程代號。
        沒有方案時 reasons 說明原因；搜尋逾時則 completed 為 False，不當成無解。

    搜尋方式：
        從「放棄 0 門、新增 0 門」開始逐層放寬，找到足夠的方案就停止，
        所以先找到的一定是改動較少的課表。

    對應需求：F10-02
    """
    if student_id not in db["students"]:
        return ReplanResult([f"找不到學生：{student_id}"], [], [], [], True)
    missing = [f"找不到課程：{item}" for item in conditions.required_ids if item not in db["courses"]]
    if missing:
        return ReplanResult(missing, [], [], [], True)

    graph = conditions.campus_graph
    original = enroll.enrolled_courses(db, student_id)
    original_ids = {course.course_id for course in original}
    minimum = conditions.min_credits
    if minimum is None:
        minimum = sum(course.credit for course in original)
    maximum = db["students"][student_id].credit_limit
    activities = manage_activities.signed_up_activities(db, student_id)
    others = _without_student(db, student_id)

    own_problems = {}
    for course in db["courses"].values():
        own_problems[course.course_id] = _course_problems(others, course, activities, conditions.blocked)
        # F2 不允許加選同教室同時段已有別的課的課程；原本已選的課不受影響
        if course.course_id not in original_ids:
            own_problems[course.course_id] += _occupied_by_course(db, course, course.classroom)
    pair_problems = {
        frozenset((first.course_id, second.course_id)): _pair_problems(db, first, second, graph)
        for first, second in combinations(sorted(db["courses"].values(), key=lambda item: item.course_id), 2)
    }

    problems = [f"{_label(course)}：{text}" for course in original for text in own_problems[course.course_id]]
    for first, second in combinations(original, 2):
        problems += pair_problems[frozenset((first.course_id, second.course_id))]
    total = sum(course.credit for course in original)
    if total < minimum:
        problems.append(f"總學分 {total} 低於最低學分 {minimum}")
    if total > maximum:
        problems.append(f"總學分 {total} 超過學分上限 {maximum}")

    required = [db["courses"][course_id] for course_id in sorted(set(conditions.required_ids))]
    problems += [f"缺少不可放棄的課程：{_label(course)}" for course in required if course.course_id not in original_ids]
    reasons = _required_reasons(required, own_problems, pair_problems, minimum, maximum)
    if reasons:
        return ReplanResult([], problems, [], reasons, True)

    required_ids = {course.course_id for course in required}
    keepable = [course for course in original
                if course.course_id not in required_ids and not own_problems[course.course_id]]
    addable = [course for _, course in sorted(db["courses"].items())
               if course.course_id not in original_ids | required_ids
               and not own_problems[course.course_id]]
    search = _Search(required, keepable, addable, pair_problems, minimum, maximum, conditions.timeout_seconds)

    found: list[list[Course]] = []
    try:
        most = search.most_credits()
        if most < minimum:
            reason = f"符合其他條件的課表最多只有 {most} 學分，低於最低學分 {minimum}"
            return ReplanResult([], problems, [], [reason], True)
        limit = conditions.limit if problems else 1
        for drop in range(len(keepable) + 1):
            for add in range(len(addable) + 1):
                if len(found) < limit:
                    search.level(len(keepable) - drop, add, found)
        completed = True
    except _Timeout:
        limit = conditions.limit
        completed = False

    alternatives = []
    for courses in found:
        courses = sorted(courses, key=lambda course: course.course_id)
        ids = [course.course_id for course in courses]
        alternatives.append(Alternative(
            tuple(courses),
            tuple(course_id for course_id in ids if course_id in original_ids),
            tuple(sorted(original_ids.difference(ids))),
            tuple(course_id for course_id in ids if course_id not in original_ids),
            sum(course.credit for course in courses),
            best_schedule.score_schedule(courses, conditions.preferences)[0],
        ))
    alternatives.sort(key=lambda item: (len(item.dropped), len(item.added), -item.score, item.kept + item.added))
    return ReplanResult([], problems, alternatives[:limit], [], completed)


def _required_reasons(
    required: list[Course], own_problems: dict, pair_problems: dict, minimum: int, maximum: int,
) -> list[str]:
    """不用搜尋就能確定無解的原因。"""
    reasons = []
    if minimum > maximum:
        reasons.append(f"最低學分 {minimum} 超過學分上限 {maximum}")
    for course in required:
        if own_problems[course.course_id]:
            reasons.append(f"必須保留的 {_label(course)} 無法安排：{'；'.join(own_problems[course.course_id])}")
    for first, second in combinations(required, 2):
        for text in pair_problems[frozenset((first.course_id, second.course_id))]:
            reasons.append(f"必須保留的課程互相衝突：{text}")
    credits = sum(course.credit for course in required)
    if credits > maximum:
        reasons.append(f"必須保留的課程共 {credits} 學分，超過學分上限 {maximum}")
    return reasons


class _Search:
    """在固定條件下搜尋課表；required 一定要選，keepable 是原課程，addable 是可新增的課程。"""

    def __init__(self, required: list[Course], keepable: list[Course], addable: list[Course],
                 pair_problems: dict, minimum: int, maximum: int, timeout_seconds: float) -> None:
        self.required = required
        self.keepable = keepable
        self.addable = addable
        self.pair_problems = pair_problems
        self.minimum = minimum
        self.maximum = maximum
        self.deadline = perf_counter() + timeout_seconds

    def _check_time(self) -> None:
        if perf_counter() >= self.deadline:
            raise _Timeout

    def _fits(self, chosen: list[Course], credits: int, course: Course) -> bool:
        return credits + course.credit <= self.maximum and not any(
            self.pair_problems[frozenset((other.course_id, course.course_id))] for other in chosen
        )

    def most_credits(self) -> int:
        """回傳可行課表的最高學分；達到最低學分就提早停止。"""
        courses = self.keepable + self.addable
        remaining = [sum(course.credit for course in courses[index:]) for index in range(len(courses) + 1)]
        best = 0

        def visit(index: int, chosen: list[Course], credits: int) -> None:
            nonlocal best
            self._check_time()
            best = max(best, credits)
            if best >= self.minimum or index == len(courses) or credits + remaining[index] <= best:
                return
            if self._fits(chosen, credits, courses[index]):
                visit(index + 1, chosen + [courses[index]], credits + courses[index].credit)
            visit(index + 1, chosen, credits)

        visit(0, self.required, sum(course.credit for course in self.required))
        return best

    def level(self, keep: int, add: int, found: list[list[Course]]) -> None:
        """找出剛好保留 keep 門、新增 add 門的所有可行課表，加進 found。"""
        largest = sorted((course.credit for course in self.addable), reverse=True)

        def choose(pool: list[Course], count: int, start: int, chosen: list[Course], credits: int,
                   done: Callable[[list[Course], int], None]) -> None:
            self._check_time()
            if count == 0:
                done(chosen, credits)
                return
            for index in range(start, len(pool) - count + 1):
                if self._fits(chosen, credits, pool[index]):
                    choose(pool, count - 1, index + 1, chosen + [pool[index]], credits + pool[index].credit, done)

        def add_courses(chosen: list[Course], credits: int) -> None:
            if credits + sum(largest[:add]) >= self.minimum:
                choose(self.addable, add, 0, chosen, credits, finish)

        def finish(chosen: list[Course], credits: int) -> None:
            if credits >= self.minimum:
                found.append(chosen)

        choose(self.keepable, keep, 0, self.required, sum(course.credit for course in self.required), add_courses)


# ---- 事件 3：教室停用

def _occupied_by_course(db: dict, course: Course, room: str) -> list[str]:
    """列出教室在這門課的時段已有的其他課程。"""
    return [
        f"教室衝堂：{time_rules.slot_text(day, periods)}，{room} 已有課程 {_label(other)}"
        for other in db["courses"].values()
        if other.course_id != course.course_id and other.classroom == room
        for day, periods in time_rules.find_conflicts(course.schedule, other.schedule).items()
    ]


def _occupied(db: dict, course: Course, room: str) -> list[str]:
    """列出教室在這門課的時段已有的其他課程和活動。"""
    return _occupied_by_course(db, course, room) + [
        f"教室衝堂：{time_rules.slot_text(day, periods)}，{room} 已有活動 {activity.activity_id} {activity.activity_name}"
        for activity in db["activities"].values() if activity.classroom == room
        for day, periods in time_rules.find_conflicts(course.schedule, _activity_slots(activity)).items()
    ]


def close_classroom(
    db: dict, classroom_id: str, campus_graph: campus_map.Graph | None = None,
    limit: int = 3, timeout_seconds: float = 5.0,
) -> RoomResult:
    """事件 3：教室臨時停用，替裡面的課程和活動另外安排教室；上課時間和選課都不變。

    參數：
        db：全部資料，不會被修改
        classroom_id：停用的教室
        campus_graph：校園地圖；有給時，不可讓原本走得到的學生變成走不到
        limit：最多列出幾組安排
        timeout_seconds：秒數上限

    回傳：
        RoomResult。課程要容量足夠（以人數上限計算）且時段空著；活動沿用 F4 的教室條件。
        優先選同一棟，其次容量較小，再依教室代號；每一組都安排了所有受影響的項目。
        無法全部安排時 plans 是 []，reasons 逐間說明不能用的原因

    對應需求：F10-01、F10-02
    """
    if classroom_id not in db["classrooms"]:
        return RoomResult([f"找不到教室：{classroom_id}"], [], [], [], True)
    items: list[tuple[str, Course | Activity]] = [
        ("課程", course) for _, course in sorted(db["courses"].items()) if course.classroom == classroom_id
    ]
    items += [
        ("活動", activity) for _, activity in sorted(db["activities"].items()) if activity.classroom == classroom_id
    ]
    building = db["classrooms"][classroom_id].building
    rooms = sorted(
        (room for room in db["classrooms"].values() if room.classroom_id != classroom_id),
        key=lambda room: (room.building != building, room.capacity, room.classroom_id),
    )
    # 原本就走不到的學生不是這次停用造成的，不列入限制
    walkers = [] if campus_graph is None else [
        student_id for student_id in sorted(db["students"])
        if not campus_map.travel_problems(db, enroll.enrolled_courses(db, student_id), campus_graph)
    ]
    deadline = perf_counter() + timeout_seconds
    plans: list[RoomPlan] = []

    def room_problems(current: dict, item: Course | Activity, room: str) -> list[str]:
        if isinstance(item, Activity):
            return manage_activities.classroom_problems(current, item, room)
        problems = []
        capacity = db["classrooms"][room].capacity
        if capacity < item.students_limit:
            problems.append(f"容量不足，可坐 {capacity} 人，需要 {item.students_limit} 人")
        problems += _occupied(current, item, room)
        if problems or campus_graph is None:
            return problems
        moved = _move(current, item, room)
        for student_id in walkers:
            courses = enroll.enrolled_courses(moved, student_id)
            # 還沒換教室的課先不檢查，等換好再檢查
            settled = [course for course in courses if course.classroom != classroom_id]
            if any(course.course_id == item.course_id for course in settled):
                problems += [f"移動時間不足（{student_id}）：{text}"
                             for text in campus_map.travel_problems(moved, settled, campus_graph)]
        return problems

    def visit(index: int, current: dict, moves: tuple[RoomMove, ...]) -> None:
        if perf_counter() >= deadline:
            raise _Timeout
        if index == len(items):
            plans.append(RoomPlan(moves))
            return
        kind, item = items[index]
        for room in rooms:
            if len(plans) < limit and not room_problems(current, item, room.classroom_id):
                move = RoomMove(kind, _item_id(item), classroom_id, room.classroom_id)
                visit(index + 1, _move(current, item, room.classroom_id), moves + (move,))

    completed = True
    try:
        visit(0, db, ())
    except _Timeout:
        completed = False

    affected = [f"{kind} {_item_label(item)}" for kind, item in items]
    reasons = []
    if completed and not plans:
        for (_, item), label in zip(items, affected):
            unusable = [(room.classroom_id, room_problems(db, item, room.classroom_id)) for room in rooms]
            if all(problems for _, problems in unusable):
                reasons.append(f"{label} 沒有可用的教室：")
                reasons += [f"  - {room_id}：{'；'.join(problems)}" for room_id, problems in unusable]
        if not reasons:
            reasons.append("每個項目都有教室可用，但彼此搶用教室或移動時間不足，無法同時安排")
    return RoomResult([], affected, plans, reasons, completed)


def _item_id(item: Course | Activity) -> str:
    return item.activity_id if isinstance(item, Activity) else item.course_id


def _item_label(item: Course | Activity) -> str:
    return f"{item.activity_id} {item.activity_name}" if isinstance(item, Activity) else _label(item)


def _move(db: dict, item: Course | Activity, room: str) -> dict:
    """回傳把一門課或一項活動換到另一間教室的 db 副本。"""
    key = "activities" if isinstance(item, Activity) else "courses"
    return db | {key: db[key] | {_item_id(item): replace(item, classroom=room)}}
