"""
課程管理：課程的新增、修改、刪除、取消和查詢。
新增、修改前用 data_checks 檢查；不 print、不讀寫檔案。
"""

from data_formats import Course
import data_checks
import manage_activities
import time_rules
# 改：拿掉 import save_load，以及 add_course、update_course、delete_course、cancel_course 裡的 save_load.save_data(db,"data")。
# 存檔由 main.py 負責，manage 只改 db；不然跑 pytest 會把測試用的資料寫進 data/。


def occupied_by_courses(db: dict, course: Course, classroom_id: str) -> list[str]:
    """列出教室在這門課的時段已有的其他課程。

    回傳：
        "教室衝堂：{時段}，{教室} 已有課程 {課程代號} {課程名稱}" 的清單

    對應需求：F2-03、F10-02
    """
    return [
        f"教室衝堂：{time_rules.slot_text(day, periods)}，{classroom_id} 已有課程 {other.course_id} {other.course_name}"
        for other in db["courses"].values()
        if other.course_id != course.course_id and other.classroom == classroom_id
        for day, periods in time_rules.find_conflicts(course.schedule, other.schedule).items()
    ]


def occupied_problems(db: dict, course: Course, classroom_id: str) -> list[str]:
    """列出教室在這門課的時段已有的其他課程和活動。活動只辦一次，但只要星期和節次重疊就算占用。

    對應需求：F2-03、F4-06、F10-02
    """
    problems = occupied_by_courses(db, course, classroom_id)
    for activity in db["activities"].values():
        if activity.classroom != classroom_id:
            continue
        slots = manage_activities.activity_schedule(activity.date, activity.start_time, activity.end_time)
        for day, periods in time_rules.find_conflicts(course.schedule, slots).items():
            problems.append(
                f"教室衝堂：{time_rules.slot_text(day, periods)}，{classroom_id} 已有活動 "
                f"{activity.activity_id} {activity.activity_name}"
            )
    return problems


def capacity_problems(db: dict, course: Course) -> list[str]:
    """檢查教室是否坐得下課程的人數上限。

    回傳：
        坐得下時是 []，否則是 ["容量不足：{教室} 可坐 {容量} 人，課程上限 {人數上限} 人"]
    """
    capacity = db["classrooms"][course.classroom].capacity
    if capacity >= course.students_limit:
        return []
    return [f"容量不足：{course.classroom} 可坐 {capacity} 人，課程上限 {course.students_limit} 人"]


def student_problems(db: dict, course: Course) -> list[str]:
    """課程修改後，檢查已選這門課的學生是否仍符合 F2 的規則。

    參數：
        db：全部資料，裡面仍是修改前的課程
        course：修改後的課程

    回傳：
        錯誤清單，依下列順序：
            "人數上限不可低於已選人數：{人數上限} < {已選人數}"
            "{學號} 會衝堂：{時段}，已選課程／已報名活動 {代號} {名稱}"
            "{學號} 會超過學分上限：{學分} > {學分上限}"

    對應需求：F1-04、F2-01～F2-05
    """
    errors = []
    enrolled = count_enrolled(db, course.course_id)
    if course.students_limit < enrolled:
        errors.append(f"人數上限不可低於已選人數：{course.students_limit} < {enrolled}")
    for enrollment in db["enrollments"]:
        if enrollment.course_id != course.course_id or enrollment.student_id not in db["students"]:
            continue
        student = db["students"][enrollment.student_id]
        others = [
            db["courses"][item.course_id] for item in db["enrollments"]
            if item.student_id == student.student_id and item.course_id != course.course_id
        ]
        used = [("已選課程", other.course_id, other.course_name, other.schedule) for other in others]
        for item in manage_activities.signed_up_activities(db, student.student_id):
            slots = manage_activities.activity_schedule(item.date, item.start_time, item.end_time)
            used.append(("已報名活動", item.activity_id, item.activity_name, slots))
        for kind, item_id, name, schedule in used:
            for day, periods in time_rules.find_conflicts(course.schedule, schedule).items():
                errors.append(f"{student.student_id} 會衝堂：{time_rules.slot_text(day, periods)}，{kind} {item_id} {name}")
        credits = course.credit + sum(other.credit for other in others)
        if credits > student.credit_limit:
            errors.append(f"{student.student_id} 會超過學分上限：{credits} > {student.credit_limit}")
    return errors


def add_course(db: dict, course: Course) -> list[str]:
    """新增一門課程；有錯誤時不新增。

    參數：
        db：全部資料
        course：要新增的課程

    回傳：
        data_checks.check_course 的錯誤清單；沒有錯誤時再檢查教室容量和教室衝堂。
        都沒有問題時新增成功，回傳 []

    例子：
        add_course(db, Course("CS101", "計算機概論", 3, True, "李老師", 60, "EN201", {"1": [1, 2]})) → []
        再新增一次同一門課 → ["課程代號已存在：CS101"]

    對應需求：F1-01、F2-03
    """
    errors = data_checks.check_course(db, course, True)
    if not errors:
        errors = capacity_problems(db, course) + occupied_problems(db, course, course.classroom)
    if not errors:
        db["courses"][course.course_id] = course
    return errors

def update_course(db: dict, course: Course) -> list[str]:
    """修改一門課程，用新資料取代同代號的舊資料；有錯誤時不修改。

    參數：
        db：全部資料
        course：修改後的課程

    回傳：
        data_checks.check_course 的錯誤清單；沒有錯誤時再檢查教室容量、教室衝堂，
        以及已選這門課的學生是否仍符合規則。都沒有問題時修改成功，回傳 []

    例子：
        update_course(db, Course("CS101", "計算機概論", 4, True, "李老師", 60, "EN201", {"1": [1, 2]})) → []
        update_course(db, Course("CS999", "演算法", 3, True, "王老師", 50, "EN201", {"2": [3]})) → ["找不到課程：CS999"]

    對應需求：F1-01、F2-03
    """
    errors = data_checks.check_course(db, course, False)
    if not errors:
        errors = capacity_problems(db, course) + occupied_problems(db, course, course.classroom)
        errors += student_problems(db, course)
    if not errors:
        db["courses"][course.course_id] = course
    return errors

def count_enrolled(db: dict, course_id: str) -> int:
    """計算一門課程目前的選課人數。

    參數：
        db：全部資料
        course_id：課程代號

    回傳：
        選課人數

    例子（CS102 有 2 人選）：
        count_enrolled(db, "CS102") → 2

    對應需求：F1-09
    """
    return sum(enrollment.course_id == course_id for enrollment in db["enrollments"])

def delete_course(db: dict, course_id: str) -> list[str]:
    """刪除一門課程；已有學生選修時不刪除。

    參數：
        db：全部資料
        course_id：課程代號

    回傳：
        錯誤清單，刪除成功時是 []。錯誤文字：
            "找不到課程：{課程代號}"
            "{課程代號} 已有學生選修，請改用取消課程"

    例子（CS101 沒人選、CS102 有人選）：
        delete_course(db, "CS101") → []
        delete_course(db, "CS102") → ["CS102 已有學生選修，請改用取消課程"]

    對應需求：F1-01、F1-06
    """
    if course_id not in db["courses"]:
        return [f"找不到課程：{course_id}"]
    if count_enrolled(db,course_id) == 0:
        del db["courses"][course_id]
        return []
    else:
        return [f"{course_id} 已有學生選修，請改用取消課程"]



def cancel_course(db: dict, course_id: str) -> list[str]:
    """取消一門課程：刪除這門課的所有選課紀錄，再刪除課程。

    參數：
        db：全部資料
        course_id：課程代號

    回傳：
        錯誤清單，取消成功時是 []。錯誤文字："找不到課程：{課程代號}"

    例子：
        cancel_course(db, "CS102") → []
        cancel_course(db, "CS999") → ["找不到課程：CS999"]

    對應需求：F1-06
    """
    if course_id not in db["courses"]:
        return [f"找不到課程：{course_id}"]
    db["enrollments"] = [item for item in db["enrollments"] if item.course_id != course_id]
    del db["courses"][course_id]
    return []


def get_course(db: dict, course_id: str) -> Course | None:
    """用課程代號查一門課程。

    參數：
        db：全部資料
        course_id：課程代號

    回傳：
        找到時回傳 Course，找不到時回傳 None

    例子：
        get_course(db, "CS101") → Course("CS101", "計算機概論", ...)
        get_course(db, "CS999") → None

    對應需求：F1-01
    """
    if course_id not in db["courses"]:
        return None
    try:
        Course_data = Course(course_id,
                        db["courses"][course_id].course_name,
                        db["courses"][course_id].credit,
                        db["courses"][course_id].is_required,
                        db["courses"][course_id].instructor,
                        db["courses"][course_id].students_limit,
                        db["courses"][course_id].classroom,
                        db["courses"][course_id].schedule
                        )
    except:
        Course_data = Course(course_id,
                            db["courses"][course_id]["course_name"],
                            db["courses"][course_id]["credit"],
                            db["courses"][course_id]["is_required"],
                            db["courses"][course_id]["instructor"],
                            db["courses"][course_id]["students_limit"],
                            db["courses"][course_id]["classroom"],
                            db["courses"][course_id]["schedule"]
                            )
    return Course_data





def search_courses(
    db: dict,
    course_id: str | None = None,
    instructor: str | None = None,
    day: str | None = None,
    is_required: bool | None = None,
    has_seats: bool | None = None,
) -> list[Course]:
    """依條件查詢課程；沒給的條件不篩選。

    參數：
        db：全部資料
        course_id：課程代號
        instructor：授課教師
        day：星期 "1"～"7"，找這天有上課的課程
        is_required：True 只找必修，False 只找選修
        has_seats：True 只找還有名額的課程，False 只找額滿的課程

    回傳：
        符合所有條件的課程清單，依課程代號排序

    例子：
        search_courses(db, instructor="王老師") → 王老師的所有課程
        search_courses(db, day="2", has_seats=True) → 星期二有課、還有名額的課程

    對應需求：F1-09
    """
    def matches(course: Course) -> bool:
        return (
            (course_id is None or course.course_id == course_id)
            and (instructor is None or course.instructor == instructor)
            and (day is None or day in course.schedule)
            and (is_required is None or course.is_required == is_required)
            and (has_seats is None or (count_enrolled(db, course.course_id) < course.students_limit) == has_seats)
        )

    return [db["courses"][key] for key in sorted(db["courses"]) if matches(db["courses"][key])]
