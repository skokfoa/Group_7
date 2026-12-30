"""
櫃檯：顯示選單、讀使用者輸入、呼叫各模組、印出結果；啟動時載入資料，修改成功後存檔。
輸入只盡量轉成數字，對錯一律交給 data_checks 判斷。
"""

from typing import Any

from data_formats import Classroom, Course, Student , Activity
from F8 import F8_23
import best_schedule
import campus_map
import course_filter
import data_checks
import enroll
import manage_classrooms
import manage_courses
import manage_students
import manage_activities
import reschedule
import save_load
import schedule_benchmark
import time_rules
import timetable

DATA_DIR = "data"
SEARCH_TIMEOUT = 5.0  # 最佳課表每次搜尋的秒數上限
MAX_SHOWN = 10  # 最佳課表最多列出幾組
NOT_DONE = "NOT_DONE"  # run() 遇到還沒寫好的函式時回傳這個


def to_int(text: str) -> Any:
    """把輸入轉成整數，轉不了就原樣回傳。

    參數：
        text：使用者輸入

    回傳：
        整數，或原本的文字。型別標成 Any，因為轉不了的文字會照樣放進資料物件，
        再由 data_checks 檢查並回報錯誤

    例子：
        to_int("3") → 3
        to_int("abc") → "abc"
    """
    try:
        return int(text)
    except ValueError:
        return text


def split_items(text: str) -> list[str]:
    """把用逗號隔開的輸入拆成清單；接受全形逗號和頓號，並去除空白和空項目。

    例子：
        split_items("投影機， 冷氣") → ["投影機", "冷氣"]
        split_items("") → []
    """
    parts = text.replace("，", ",").replace("、", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


def to_schedule(text: str) -> dict:
    """把上課時段輸入轉成 schedule；同一天寫兩次會合併，重複的節次只留一個，節次文字轉不了就原樣保留。

    參數：
        text：格式為「星期:節次,節次」，多天用空白隔開

    回傳：
        {星期: [節次]}

    例子：
        to_schedule("1:3,4 2:b") → {"1": [3, 4], "2": [11]}
        to_schedule("1:3 1:4") → {"1": [3, 4]}

    對應需求：F1-05
    """
    schedule = {}
    for part in text.replace("：", ":").replace("，", ",").split():
        day, _, periods = part.partition(":")
        if day not in schedule:
            schedule[day] = []
        for p in periods.split(","):
            number = time_rules.period_to_number(p)
            value = number if number is not None else p
            if value not in schedule[day]:
                schedule[day].append(value)
    return schedule


def has_errors(errors: list[str]) -> bool:
    """印出輸入錯誤；有任何錯誤時回傳 True，讓選單停止並回到主選單。"""
    for error in errors:
        print(f"錯誤：{error}")
    return bool(errors)


def credit_errors(min_credits: int, max_credits: int | None = None) -> list[str]:
    """檢查輸入的學分範圍；選單 8、9、12 共用。最高學分可以不給。"""
    if min_credits < 0:
        return [f"最低學分不可為負數：{min_credits}"]
    if max_credits is not None and min_credits > max_credits:
        return [f"最低學分大於最高學分：{min_credits} > {max_credits}"]
    return []


def missing_student(db: dict, student_id: str) -> bool:
    """學號不存在時印出錯誤並回傳 True。"""
    return has_errors([] if student_id in db["students"] else [f"找不到學生：{student_id}"])


def run(func, *args) -> Any:
    """呼叫一個模組函式；還沒寫好的函式只印提示，不讓程式中斷。

    參數：
        func：要呼叫的函式
        args：傳給函式的參數

    回傳：
        函式的回傳值；還沒寫好時回傳 NOT_DONE

    例子：
        run(manage_courses.get_course, db, "CS101") → Course 或 None
    """
    try:
        return func(*args)
    except NotImplementedError:
        print("這個功能還沒完成")
        return NOT_DONE


def report(db: dict, errors: list[str] | None) -> None:
    """印出修改結果；成功就存檔。

    參數：
        db：全部資料
        errors：修改函式回傳的錯誤清單，或 NOT_DONE

    回傳：
        無
    """
    if errors == NOT_DONE:
        return
    if errors:
        for e in errors:
            print("錯誤：" + e)
    else:
        save_load.save_data(db, DATA_DIR)
        print("完成，已存檔")


def show(found, missing: str) -> None:
    """印出查一筆的結果。

    參數：
        found：查詢函式的回傳值（物件、None 或 NOT_DONE）
        missing：找不到時要印的文字

    回傳：
        無
    """
    if found == NOT_DONE:
        return
    print(found if found is not None else missing)


def input_course(course_id: str) -> Course:
    """依序詢問課程欄位，組成 Course。"""
    return Course(
        course_id,
        input("課程名稱："),
        to_int(input("學分：")),
        input("必修請輸入 y，選修直接按 Enter：").strip().lower() == "y",
        input("授課教師："),
        to_int(input("人數上限：")),
        input("教室代號："),
        to_schedule(input("上課時段（例 1:3,4 2:b）：")),
    )


def input_student(student_id: str) -> Student:
    """依序詢問學生欄位，組成 Student。"""
    limit = input("學分上限（直接按 Enter 為 24）：")
    return Student(student_id, input("姓名："), input("系級："),
                   to_int(limit) if limit else 24)


def input_classroom(classroom_id: str) -> Classroom:
    """依序詢問教室欄位，組成 Classroom。"""
    return Classroom(
        classroom_id,
        to_int(input("容量：")),
        split_items(input("設備（用逗號隔開）：")),
        input("大樓："),
    )

def input_activity(activity_id: str) -> Activity:
    """依序詢問活動欄位，組成 Activity。"""
    return Activity(
        activity_id,
        input("活動名稱："),
        input("日期(EX: 2026-11-05 )："),
        input("開始時間(EX: 08:05 )："),
        input("結束時間(EX: 10:05 )："),
        to_int(input("人數上限：")),
        input("活動類型："),
        split_items(input("設備（用逗號隔開）：")),
        input("教室代號："),
    )

def course_menu(db: dict) -> None:
    """課程管理選單。對應需求：F1-01、F1-06、F1-09"""
    print("1 新增  2 修改  3 刪除  4 取消課程  5 查一門  6 條件查詢")
    choice = input("請選擇：")
    course_id = ""
    if choice in ("1", "2", "3", "4", "5"):
        course_id = input("課程代號：")
    if choice == "1":
        report(db, run(manage_courses.add_course, db, input_course(course_id)))
    elif choice == "2":
        report(db, run(manage_courses.update_course, db, input_course(course_id)))
    elif choice == "3":
        report(db, run(manage_courses.delete_course, db, course_id))
    elif choice == "4":
        report(db, run(manage_courses.cancel_course, db, course_id))
    elif choice == "5":
        show(run(manage_courses.get_course, db, course_id), "找不到課程")
    elif choice == "6":
        print("不篩選的條件直接按 Enter")
        instructor = input("授課教師：") or None
        day = input("星期 1～7：") or None
        required = {"y": True, "n": False}.get(input("必修 y／選修 n："))
        seats = {"y": True, "n": False}.get(input("有名額 y／額滿 n："))
        result = run(manage_courses.search_courses, db, None, instructor, day, required, seats)
        if result != NOT_DONE:
            for course in result:
                print(course)


def student_menu(db: dict) -> None:
    """學生管理選單。對應需求：F1-01、F1-07"""
    print("1 新增  2 修改  3 刪除  4 查一位")
    choice = input("請選擇：")
    if choice not in ("1", "2", "3", "4"):
        return
    student_id = input("學號：")
    if choice == "1":
        report(db, run(manage_students.add_student, db, input_student(student_id)))
    elif choice == "2":
        report(db, run(manage_students.update_student, db, input_student(student_id)))
    elif choice == "3":
        report(db, run(manage_students.delete_student, db, student_id))
    elif choice == "4":
        show(run(manage_students.get_student, db, student_id), "找不到學生")


def classroom_menu(db: dict) -> None:
    """教室管理選單。對應需求：F1-01"""
    print("1 新增  2 修改  3 刪除  4 查一間")
    choice = input("請選擇：")
    if choice not in ("1", "2", "3", "4"):
        return
    classroom_id = input("教室代號：")
    if choice == "1":
        report(db, run(manage_classrooms.add_classroom, db, input_classroom(classroom_id)))
    elif choice == "2":
        report(db, run(manage_classrooms.update_classroom, db, input_classroom(classroom_id)))
    elif choice == "3":
        report(db, run(manage_classrooms.delete_classroom, db, classroom_id))
    elif choice == "4":
        show(run(manage_classrooms.get_classroom, db, classroom_id), "找不到教室")


def enrollment_menu(db: dict) -> None:
    """選課選單。對應需求：F2"""
    print("1 加選  2 退選  3 查已選課程")
    choice = input("請選擇：")
    if choice not in ("1", "2", "3"):
        return
    student_id = input("學號：")
    if choice == "1":
        add_and_report(db, student_id, input("課程代號："))
    elif choice == "2":
        report(db, run(enroll.drop_enrollment, db, student_id, input("課程代號：")))
    elif choice == "3":
        if missing_student(db, student_id):
            return
        courses = run(enroll.enrolled_courses, db, student_id)
        if courses == NOT_DONE:
            return
        for course in courses:
            print(f"{course.course_id} {course.course_name} {course.credit} 學分")
        print(f"共 {len(courses)} 門課")

def activity_menu(db: dict) -> None:
    """活動管理選單。對應需求：F4-01、F4-07"""
    print("1 新增  2 修改  3 取消活動  4 查一項  5 列出活動  6 找合適教室")
    choice = input("請選擇：")
    activity_id = ""
    if choice in ("1", "2", "3", "4"):
        activity_id = input("活動代號：")
    if choice == "1":
        report(db, run(manage_activities.add_activity, db, input_activity(activity_id)))
    elif choice == "2":
        report(db, run(manage_activities.update_activity, db, input_activity(activity_id)))
    elif choice == "3":
        report(db, run(manage_activities.cancel_activity, db, activity_id))
    elif choice == "4":
        acts = manage_activities.get_activity(db,activity_id)
        if acts is None:
            print("找不到活動")
        else:
            print_activity(db, acts)
    elif choice == "5":
        temp = manage_activities.list_activities(db)
        if len(temp) == 0:
            print("目前沒有活動")
        else:
            for acts in temp:
                print_activity(db, acts)
    elif choice == "6":
        find_classroom_menu(db)


def print_activity(db: dict, activity: Activity) -> None:
    """印出一項活動和目前的報名人數。"""
    print(
        f"\n活動代號：{activity.activity_id}\n活動名稱：{activity.activity_name}\n日期：{activity.date}"
        f"\n時間：{activity.start_time}～{activity.end_time}"
        f"\n報名人數：{manage_activities.count_signups(db, activity.activity_id)}/{activity.people_limit}"
        f"\n活動類型：{activity.activity_type}\n教室：{activity.classroom}"
    )


def find_classroom_menu(db: dict) -> None:
    """列出符合活動條件的教室；沒有時列出每間教室沒滿足的條件。對應需求：F4-07"""
    # 只查詢教室，活動代號、名稱、類型和教室用固定值，不會存檔
    activity = Activity(
        "", "", input("日期(EX: 2026-11-05 )："), input("開始時間(EX: 08:05 )："), input("結束時間(EX: 10:05 )："),
        to_int(input("預計人數：")), "其他", split_items(input("設備（用逗號隔開）：")), "",
    )
    ignored = ("活動代號", "活動名稱", "找不到教室")
    if has_errors([e for e in data_checks.check_activity(db, activity, True) if not e.startswith(ignored)]):
        return
    rooms = manage_activities.find_classrooms(db, activity)
    if rooms:
        print("可使用的教室：")
        for room in rooms:
            print(f"{room.classroom_id}（{room.building}，可坐 {room.capacity} 人）")
        return
    print("沒有合適的教室：")
    for classroom_id in sorted(db["classrooms"]):
        for problem in manage_activities.classroom_problems(db, activity, classroom_id):
            print(f"  - {problem}")


def sign_up_menu(db: dict) -> None:
    """活動報名選單。對應需求：F4-08"""
    print("1 報名活動  2 取消報名  3 查已報名活動")
    choice = input("請選擇：")
    if choice not in ("1", "2", "3"):
        return
    student_id = input("學號：")
    
    if choice == "1":
        activity_id = input("活動代號：")
        add_and_report_activity(db,student_id,activity_id)
    elif choice =='2':
        activity_id = input("活動代號：")
        temp = manage_activities.drop_activity(db,student_id,activity_id)
        if temp == []:
            save_load.save_data(db, DATA_DIR)
            print("完成:已存檔")
        else:
            for i,e in enumerate(temp,start=1):
                print(f"錯誤 {i} : {e}")
    elif choice == "3":
        if missing_student(db, student_id):
            return
        temp = manage_activities.signed_up_activities(db,student_id)
        if len(temp) == 0:
            print("沒有已報名的活動")
        else:
            for acts in temp:
                print_activity(db, acts)
def add_and_report_activity(db: dict, student_id: str, activity_id: str) -> None:
    temp = manage_activities.sign_up(db,student_id,activity_id)
    if temp == []:
        save_load.save_data(db, DATA_DIR)
        print("完成:已存檔")
    else:
        for i,e in enumerate(temp,start=1):
            print(f"錯誤 {i} : {e}")
def add_and_report(db: dict, student_id: str, course_id: str) -> None:
    """加選一門課，照作業 F2 的範例格式印出結果；成功就存檔。

    參數：
        db：全部資料
        student_id：學號
        course_id：課程代號

    回傳：
        無
    """
    before = run(enroll.total_credits, db, student_id)
    taken = run(enroll.enrolled_courses, db, student_id)
    errors = run(enroll.add_enrollment, db, student_id, course_id)
    if NOT_DONE in (before, taken, errors):
        return
    student = manage_students.get_student(db, student_id)
    course = manage_courses.get_course(db, course_id)

    print(f"學生：{student_id}")
    print(f"欲加選：{course_id} {course.course_name if course else ''}")
    if errors:
        print("選課結果：失敗")
        for i, e in enumerate(errors, start=1):
            print(f"衝突 {i}：{e}")
    else:
        save_load.save_data(db, DATA_DIR)
        print("選課結果：成功，已存檔")
    if student and course and course not in taken:
        print(f"目前學分：{before}")
        print(f"加選後學分：{before + course.credit}")
        print(f"學分上限：{student.credit_limit}")


def print_timetable(table: list[list[str]]) -> None:
    """印出 7 × 12 的課表，一列是一個節次。

    參數：
        table：timetable.build_timetable 的課表

    回傳：
        無
    """
    # 一格有多個代號時放寬欄寬；星期是全形字，佔兩個字元寬
    width = max(7, *(len(cell) + 2 for row in table for cell in row))
    print("節次  " + "".join(f"{time_rules.day_to_text(str(d))[-1]:^{width - 1}}" for d in range(1, 8)))
    for p in range(1, 13):
        cells = ""
        for d in range(1, 8):
            cells += f"{table[d - 1][p - 1] or '-':^{width}}"
        print(f"{time_rules.period_to_text(p):^4}  {cells}")


def timetable_menu(db: dict) -> None:
    """個人課表選單。對應需求：F3"""
    student_id = input("學號：")
    if missing_student(db, student_id):
        return
    courses = run(enroll.enrolled_courses, db, student_id)
    if courses == NOT_DONE:
        return
    activities = manage_activities.signed_up_activities(db, student_id)
    table = run(timetable.build_timetable, courses, activities)
    if table == NOT_DONE:
        return
    print("1 看課表  2 查詢  3 找連續空堂  4 統計")
    choice = input("請選擇：")
    if choice == "1":
        print_timetable(table)
        if activities:
            print("已報名活動（只在當天舉行）：")
            for activity in activities:
                print(f"{activity.activity_id} {activity.activity_name}：{activity.date} {activity.start_time}～{activity.end_time}")
    elif choice == "2":
        print("不篩選的條件直接按 Enter")
        day = input("星期 1～7：") or None
        period_text = input("節次 1～9、a～c：")
        period = time_rules.period_to_number(period_text)
        course_id = input("課程或活動代號：") or None
        # 只有空白代表不篩選；打錯的星期或節次要回報，不能當成不篩選
        asked: dict[str, Any] = {day or "1": [period if period_text and period is not None else period_text or 1]}
        if has_errors(data_checks.check_schedule(asked)):
            return
        result = run(timetable.search_timetable, table, day, period, course_id)
        if result != NOT_DONE:
            for d, p, cid in result:
                print(f"{time_rules.slot_text(d, [p])}：{cid}")
            if not result:
                print("沒有符合的課程或活動")
    elif choice == "3":
        days = input("星期，用空白隔開（例 1 2 3）：").split()
        first = time_rules.period_to_number(input("從第幾節："))
        last = time_rules.period_to_number(input("到第幾節："))
        length = to_int(input("至少連續幾節："))
        if first is None or last is None or not isinstance(length, int):
            print("錯誤：節次或節數不合法")
            return
        if not days:
            print("錯誤：至少輸入一個星期")
            return
        if not all(time_rules.is_valid_day(d) for d in days):
            print("錯誤：星期不合法")
            return
        try:
            result = run(timetable.find_free_slots, table, days, first, last, length)
        except ValueError as error:
            print(f"錯誤：{error}")
            return
        if result != NOT_DONE:
            for d, start, end in result:
                print(f"{time_rules.day_to_text(d)}第 {time_rules.period_to_text(start)}～{time_rules.period_to_text(end)} 節")
            if not result:
                print("沒有符合的空堂")
    elif choice == "4":
        stats = run(timetable.timetable_stats, courses)
        if stats != NOT_DONE:
            for d in range(1, 8):
                print(f"{time_rules.day_to_text(str(d))}：{stats['daily'][str(d)]} 節")
            print(f"每週總學分：{stats['credits']}")
            print(f"空堂數：{stats['gaps']}")


def best_schedule_menu(db: dict) -> None:
    """讀取 F7 條件並印出依偏好排序的可行課表；不修改選課資料。"""
    print("課程代號請用空白隔開；沒有項目可直接按 Enter")
    required = input("必修課程：").split()
    electives = input("候選選修課程：").split()
    min_credits = to_int(input("最低學分："))
    max_credits = to_int(input("最高學分："))
    if not isinstance(min_credits, int) or not isinstance(max_credits, int):
        print("錯誤：學分上下限必須是整數")
        return
    blocked = to_schedule(input("不可上課時段（例 1:1,2 3:4）："))
    preferred = input("偏好課程：").split()
    check_travel = input("是否檢查教室間步行時間（y/N）：").strip().lower() == "y"
    weights_text = input("自訂權重 days,gaps,early,compact,preferred（直接按 Enter 使用預設）：")
    preferences: dict[str, Any] = {"preferred_courses": preferred}
    if weights_text:
        values = [to_int(value.strip()) for value in weights_text.split(",")]
        if len(values) != 5 or not all(isinstance(value, int) for value in values):
            print("錯誤：請輸入五個整數權重")
            return
        preferences["weights"] = dict(zip(
            ("campus_days", "gaps", "early", "compact", "preferred_courses"), values,
        ))
    campus_graph = load_graph() if check_travel else None
    errors = [f"找不到課程：{item}" for item in dict.fromkeys(required + electives) if item not in db["courses"]]
    errors += credit_errors(min_credits, max_credits)
    if has_errors(errors + data_checks.check_schedule(blocked)):
        return
    conditions = (db, required, electives, min_credits, max_credits, blocked, preferences)
    report = best_schedule.search_schedules(
        *conditions, campus_graph=campus_graph, timeout_seconds=SEARCH_TIMEOUT,
    )
    results = report.recommendations
    print(f"回溯搜尋：{report.nodes} 個節點，{report.elapsed_seconds * 1000:.1f} 毫秒")
    if not report.completed:
        print(f"搜尋未完成：超過 {SEARCH_TIMEOUT:g} 秒，以下只是已找到的部分課表，請減少候選課程")
    elif not results:
        print("沒有符合所有必要條件的課表")
    if len(results) > MAX_SHOWN:
        print(f"可行課表共 {len(results)} 組，列出分數最高的 {MAX_SHOWN} 組")
    for index, result in enumerate(results[:MAX_SHOWN], start=1):
        course_ids = " ".join(course.course_id for course in result.courses)
        print(f"{index}. {course_ids}｜{result.credits} 學分｜分數 {result.score:g}｜{result.metrics}")
    if campus_graph is None:
        return
    without_travel = best_schedule.search_schedules(*conditions, timeout_seconds=SEARCH_TIMEOUT)
    rejected = best_schedule.explain_travel(db, without_travel.recommendations, campus_graph)
    if rejected:
        more = f"，列出分數最高的 {MAX_SHOWN} 組" if len(rejected) > MAX_SHOWN else ""
        partial = "" if without_travel.completed else "（搜尋逾時，只含已找到的部分）"
        print(f"因移動時間不可行的課表：{len(rejected)} 組{partial}{more}")
    for result, problems in rejected[:MAX_SHOWN]:
        print("不可行：" + " ".join(course.course_id for course in result.courses))
        for problem in problems:
            print(f"  - {problem}")


def course_filter_menu(db: dict) -> None:
    """讀取 F5 篩選條件並印出候選課程與可行性問題；不修改資料。"""
    print("課程代號請用空白隔開；沒有項目可直接按 Enter")
    wanted = input("希望修習課程：").split()
    required = input("必修課程：").split()
    min_credits = to_int(input("最低學分："))
    max_credits = to_int(input("最高學分："))
    if not isinstance(min_credits, int) or not isinstance(max_credits, int):
        print("錯誤：學分上下限必須是整數")
        return

    blocked = to_schedule(input("不可上課時段（例 1:1,2 3:4）："))
    days = input("偏好星期（用空白隔開；直接按 Enter 不限）：").split()

    # 上下限顛倒由 filter_courses 列為條件可行性問題，這裡只檢查負數
    if has_errors(credit_errors(min_credits) + data_checks.check_schedule(blocked | {day: [] for day in days if day not in blocked})):
        return

    candidates, errors = course_filter.filter_courses(
        db,
        wanted,
        required,
        min_credits,
        max_credits,
        blocked,
        days,
    )

    print("候選課程：")
    if candidates:
        for course in candidates:
            print(f"{course.course_id} {course.course_name} {course.credit} 學分")
    else:
        print("無")

    unavailable = course_filter.explain_wanted(db, wanted, required, blocked, days)
    if unavailable:
        print("希望課程未列入的原因：")
        for line in unavailable:
            print(f"  - {line}")

    if errors:
        print("條件可行性問題：")
        for index, error in enumerate(errors, start=1):
            print(f"{index}. {error}")


def search_comparison_menu(db: dict) -> None:
    """執行 F8 合成資料比較，再用正式課程比較 F7＋F8＋F9 整合後的搜尋；不修改資料。"""
    print("F8 搜尋演算法比較（每種演算法每組資料預設 5 秒上限）")
    F8_23.main([])
    graph = load_graph()
    print("\nF7＋F8＋F9 整合比較（正式課程；時間為 5 次中位數）")
    for line in schedule_benchmark.report_lines(db, graph):
        print(line)


def campus_route_menu(_db: dict) -> None:
    """F9：查詢兩棟建築物之間的最少路線（BFS）與最短步行時間（Dijkstra）；不修改資料。"""
    graph = load_graph()
    print("建築物：" + "、".join(graph))
    start = input("起點建築物：").strip()
    goal = input("終點建築物：").strip()
    path = campus_map.bfs_path(graph, start, goal)
    fastest = campus_map.dijkstra_path(graph, start, goal)
    if path is None or fastest is None:
        print(f"找不到從 {start} 到 {goal} 的路徑")
        return
    print(f"BFS 最少路線：{' → '.join(path)}（{len(path) - 1} 段路線）")
    print(f"Dijkstra 最短時間：{' → '.join(fastest[0])}（{fastest[1]} 分鐘）")


def load_graph() -> campus_map.Graph:
    """讀取校園地圖並建立 Graph；印出略過的資料。"""
    graph, errors = campus_map.build_graph(*save_load.load_campus_map(DATA_DIR))
    for error in errors:
        print(f"地圖資料略過：{error}")
    return graph


def ask_graph() -> campus_map.Graph | None:
    """詢問是否檢查步行時間；要檢查時回傳校園地圖，否則回傳 None。"""
    return load_graph() if input("是否檢查教室間步行時間（y/N）：").strip().lower() == "y" else None


def reschedule_menu(db: dict) -> None:
    """F10：模擬四種動態事件並列出替代方案；不修改、不儲存資料。"""
    print("模擬動態事件，不會修改資料")
    print("1 課程額滿  2 教師更改上課時間  3 教室臨時停用  4 新增必須參加的活動")
    choice = input("請選擇：")
    student_id = ""
    graph = None
    if choice == "1":
        student_id = input("學號：")
        event = reschedule.course_becomes_full(db, student_id, input("額滿的課程代號："))
    elif choice == "2":
        course_id = input("改時間的課程代號：")
        event = reschedule.teacher_changes_time(db, course_id, to_schedule(input("新的上課時段（例 1:3,4 2:b）：")))
        if not event.errors:
            graph = ask_graph()
            affected = reschedule.affected_students(event.db, course_id, graph)
            if not affected:
                print("沒有學生的課表因此受影響，不需重新規劃")
                return
            print("受影響的學生：" + "、".join(affected))
            student_id = input("要重新規劃的學號：")
    elif choice == "3":
        room_closure_menu(db)
        return
    elif choice == "4":
        student_id = input("學號：")
        activity_id = input("活動代號（不存在時接著輸入新活動）：")
        activity = manage_activities.get_activity(db, activity_id) or input_activity(activity_id)
        event = reschedule.add_required_activity(db, student_id, activity)
    else:
        print("錯誤：沒有這個事件")
        return
    if event.errors:
        for error in event.errors:
            print(f"錯誤：{error}")
        return

    minimum_text = input("最低學分（直接按 Enter 使用原課表學分）：")
    minimum = to_int(minimum_text) if minimum_text else None
    if minimum is not None and not isinstance(minimum, int):
        print("錯誤：最低學分必須是整數")
        return
    if minimum is not None and has_errors(credit_errors(minimum)):
        return
    required = tuple(input("不可放棄的課程（用空白隔開）：").split())
    preferred = input("偏好課程（用空白隔開）：").split()
    blocked = to_schedule(input("不可上課時段（例 1:1,2 3:4）："))
    if choice != "2":  # 事件 2 已在找受影響的學生前問過
        graph = ask_graph()
    if has_errors(data_checks.check_schedule(blocked)):
        return
    conditions = reschedule.Conditions(
        min_credits=minimum, required_ids=required, preferences={"preferred_courses": preferred},
        blocked=blocked, campus_graph=graph, timeout_seconds=SEARCH_TIMEOUT,
    )
    print_replan(event.notes, reschedule.replan(event.db, student_id, conditions))


def print_replan(notes: list[str], result: reschedule.ReplanResult) -> None:
    """印出事件後的問題，以及替代課表或無解的原因。"""
    for error in result.errors:
        print(f"錯誤：{error}")
    if result.errors:
        return
    for note in notes:
        print(note)
    if not result.problems:
        print("原課表仍符合所有條件，不需調整")
        return
    print("事件後原課表的問題：")
    for problem in result.problems:
        print(f"  - {problem}")
    if not result.completed:
        print(f"搜尋未完成：超過 {SEARCH_TIMEOUT:g} 秒，以下只是已找到的部分方案")
    elif not result.alternatives:
        print("沒有可行的替代方案：")
        for reason in result.reasons:
            print(f"  - {reason}")
    for index, item in enumerate(result.alternatives, start=1):
        kept, dropped, added = ("、".join(ids) or "無" for ids in (item.kept, item.dropped, item.added))
        print(f"{index}. 保留 {kept}｜放棄 {dropped}｜新增 {added}｜{item.credits} 學分｜分數 {item.score:g}")


def room_closure_menu(db: dict) -> None:
    """F10 事件 3：讀取停用的教室並印出重新安排的結果。"""
    classroom_id = input("停用的教室代號：")
    graph = ask_graph()
    result = reschedule.close_classroom(db, classroom_id, graph, timeout_seconds=SEARCH_TIMEOUT)
    for error in result.errors:
        print(f"錯誤：{error}")
    if result.errors:
        return
    if not result.affected:
        print("這間教室沒有課程或活動，不需調整")
        return
    print("需要換教室：")
    for item in result.affected:
        print(f"  - {item}")
    if not result.completed:
        print(f"搜尋未完成：超過 {SEARCH_TIMEOUT:g} 秒，以下只是已找到的部分方案")
    elif not result.plans:
        print("沒有可行的教室安排：")
        for reason in result.reasons:
            print(reason)
    for index, plan in enumerate(result.plans, start=1):
        print(f"{index}. " + "；".join(f"{move.item_id}：{move.old_room} → {move.new_room}" for move in plan.moves))
    if result.plans:
        print("上課時間與選課紀錄都不變")


def load_and_report() -> dict | None:
    """載入資料；有跳過的資料時先備份原檔再列出原因，避免之後存檔時遺失。

    參數：
        無

    回傳：
        db；整個檔案讀不出來時印出原因並回傳 None

    對應需求：F6
    """
    problems: list[tuple[str, str]] = []
    try:
        db = save_load.load_data(DATA_DIR, problems)
    except ValueError as error:
        print(f"無法載入資料：{error}")
        print("請先修正這個檔案再重新啟動；原檔沒有被更動")
        return None
    if problems:
        print(f"警告：有 {len(problems)} 筆資料有問題，已跳過，其他資料照常使用")
        for filename, reason in problems:
            print(f"  {filename} {reason}")
        filenames = list(dict.fromkeys(filename for filename, _ in problems))
        backups = "、".join(save_load.backup_files(DATA_DIR, filenames))
        print(f"之後存檔時，跳過的資料不會寫回；原檔已備份在 {DATA_DIR}：{backups}")
    return db


def main() -> None:
    """載入資料後顯示主選單，直到使用者選擇離開。"""
    db = load_and_report()
    if db is None:
        return
    menus = {"1": course_menu, "2": student_menu, "3": classroom_menu, "4":activity_menu,
             "5": enrollment_menu, "6": timetable_menu, "7": sign_up_menu,
             "8": best_schedule_menu, "9": course_filter_menu,
             "10": search_comparison_menu, "11": campus_route_menu,
             "12": reschedule_menu}
    while True:
        print(
            "\n1 課程管理  2 學生管理  3 教室管理  4 活動管理 5 選課"
            "  6 個人課表 7 選活動 8 最佳課表 9 課程篩選"
            " 10 F8 搜尋演算法比較 11 F9 校園路徑規劃 12 F10 課表重新規劃 0 離開"
        )
        choice = input("請選擇：")
        if choice == "0":
            break
        if choice in menus:
            menus[choice](db)


if __name__ == "__main__":
    main()
