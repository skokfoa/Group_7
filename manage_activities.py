"""
活動管理：活動時間換成時段、活動的新增、修改、取消和查詢，找合適的教室，以及學生報名活動。
新增、修改前用 data_checks 檢查；時段比對用 time_rules；不 print、不讀寫檔案。
"""

from datetime import datetime

from data_formats import Activity, Classroom, Signup
import data_checks
import time_rules


def activity_schedule(date: str, start_time: str, end_time: str) -> dict[str, list[int]]:
    """把活動的日期和時間換成上課時段。

    參數：
        date：日期，例如 "2026-11-05"
        start_time、end_time：開始、結束時間，例如 "18:30"、"20:00"

    回傳：
        {星期: [節次]}，格式和 Course.schedule 相同，節次由小到大。
        第 1 節是 08:10～09:00，之後每節晚一小時，第 9 節是 16:10～17:00；
        第 10～12 節（a、b、c）是 17:10～18:00、18:10～19:00、19:10～20:00。
        活動和某一節有重疊就算佔用那一節，剛好接在前後不算；一節都沒佔用時是 {}。

    例子：
        activity_schedule("2026-11-05", "18:30", "20:00") → {"4": [11, 12]}
        activity_schedule("2026-11-02", "12:00", "13:00") → {"1": [5]}

    對應需求：F4-05
    """
    day = str(datetime.strptime(date, "%Y-%m-%d").isoweekday())
    start = int(start_time[0:2]) * 60 + int(start_time[3:5])
    end = int(end_time[0:2]) * 60 + int(end_time[3:5])

    periods = []
    for period in range(1, 13):
        period_start = time_rules.period_start_minutes(period)
        period_end = time_rules.period_end_minutes(period)
        if start < period_end and period_start < end:
            periods.append(period)

    if not periods:
        return {}
    return {day: periods}


def add_activity(db: dict, activity: Activity) -> list[str]:
    """新增一項活動；有錯誤時不新增。

    參數：
        db：全部資料
        activity：要新增的活動

    回傳：
        錯誤清單，新增成功時是 []。
        先用 data_checks.check_activity 檢查，有錯誤就只回傳這些；
        沒有錯誤再用 classroom_problems 檢查 activity.classroom，回傳沒滿足的條件。

    例子（EN201 可坐 60 人、有投影機，2026-11-05 晚上沒有別的安排）：
        add_activity(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 20, "讀書會", ["投影機"], "EN201")) → []
        再新增一次同一項活動 → ["活動代號已存在：A002"]

    對應需求：F4-01、F4-06
    """
    errors = data_checks.check_activity(db,activity,True)
    if errors != []:
        return errors
    problems = classroom_problems(db, activity, activity.classroom)
    if problems != []:
        return problems
    db["activities"][activity.activity_id] = activity
    return []


def student_problems(db: dict, activity: Activity) -> list[str]:
    """活動修改後，檢查已報名的學生是否仍符合 sign_up 的規則。

    參數：
        db：全部資料，裡面仍是修改前的活動
        activity：修改後的活動

    回傳：
        錯誤清單，依下列順序：
            "人數上限不可低於已報名人數：{人數上限} < {已報名人數}"
            "{學號} 會衝堂：{時段}，已選課程／已報名活動 {代號} {名稱}"

    對應需求：F2-02、F4-08
    """
    errors = []
    count = count_signups(db, activity.activity_id)
    if activity.people_limit < count:
        errors.append(f"人數上限不可低於已報名人數：{activity.people_limit} < {count}")
    schedule = activity_schedule(activity.date, activity.start_time, activity.end_time)
    for signup in db["signups"]:
        if signup.activity_id != activity.activity_id:
            continue
        used = [
            ("已選課程", course.course_id, course.course_name, course.schedule)
            for course in (db["courses"][item.course_id] for item in db["enrollments"]
                           if item.student_id == signup.student_id)
        ]
        used += [
            ("已報名活動", other.activity_id, other.activity_name,
             activity_schedule(other.date, other.start_time, other.end_time))
            for other in signed_up_activities(db, signup.student_id)
            if other.activity_id != activity.activity_id and other.date == activity.date
        ]
        for kind, item_id, name, slots in used:
            for day, periods in time_rules.find_conflicts(schedule, slots).items():
                errors.append(f"{signup.student_id} 會衝堂：{time_rules.slot_text(day, periods)}，{kind} {item_id} {name}")
    return errors


def update_activity(db: dict, activity: Activity) -> list[str]:
    """修改一項活動，用新資料取代同代號的舊資料；有錯誤時不修改。

    參數：
        db：全部資料
        activity：修改後的活動

    回傳：
        錯誤清單，修改成功時是 []。檢查方式和 add_activity 相同，但 check_activity 的 is_new 是 False，
        並多檢查已報名的學生是否仍符合規則。

    例子：
        update_activity(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 30, "讀書會", ["投影機"], "EN201")) → []
        update_activity(db, Activity("A999", "期末說明會", "2026-12-20", "10:00", "12:00", 30, "講座", [], "EN201")) → ["找不到活動：A999"]

    對應需求：F4-01、F4-06
    """
    errors = data_checks.check_activity(db, activity, False)
    if errors != []:
        return errors
    problems = classroom_problems(db, activity, activity.classroom) + student_problems(db, activity)
    if problems != []:
        return problems
    db["activities"][activity.activity_id] = activity
    return []


def cancel_activity(db: dict, activity_id: str) -> list[str]:
    """取消一項活動：刪除這項活動的所有報名紀錄，再刪除活動。

    參數：
        db：全部資料
        activity_id：活動代號

    回傳：
        錯誤清單，取消成功時是 []。錯誤文字："找不到活動：{活動代號}"

    例子：
        cancel_activity(db, "A002") → []
        cancel_activity(db, "A999") → ["找不到活動：A999"]

    對應需求：F4-01
    """
    remaining_signups=[]
    if activity_id not in db['activities']:
        return [f'找不到活動：{activity_id}']
    for signup in db['signups']:
        if signup.activity_id != activity_id:
            remaining_signups.append(signup)
    db['signups'] = remaining_signups
    del db['activities'][activity_id]
    return []


def get_activity(db: dict, activity_id: str) -> Activity | None:
    """用活動代號查一項活動。

    參數：
        db：全部資料
        activity_id：活動代號

    回傳：
        找到時回傳 Activity，找不到時回傳 None

    例子：
        get_activity(db, "A002") → Activity("A002", "程式設計讀書會", ...)
        get_activity(db, "A999") → None

    對應需求：F4-01
    """
    if activity_id in db['activities']:
        return db["activities"][activity_id]
    return None


def list_activities(db: dict) -> list[Activity]:
    """列出所有活動。

    參數：
        db：全部資料

    回傳：
        活動清單，依日期、開始時間排序；沒有活動時是 []

    例子（有 A001 11/7、A002 11/5 兩項活動）：
        list_activities(db) → [Activity("A002", ...), Activity("A001", ...)]
        list_activities(empty_db()) → []

    對應需求：F4-01
    """
    activities=list(db['activities'].values())
    return sorted(activities,key=lambda a : (a.date,a.start_time))


def classroom_problems(db: dict, activity: Activity, classroom_id: str) -> list[str]:
    """檢查一間教室能不能給這項活動用，回傳所有沒滿足的條件。

    參數：
        db：全部資料
        activity：活動，日期和時間要合法（activity.classroom 不用填）
        classroom_id：要檢查的教室代號，必須存在

    回傳：
        沒滿足的條件清單，教室可以用時是 []。全部檢查完才回報，依下列順序：
            容量至少是預計人數 → "容量不足：{教室} 可坐 {容量} 人，活動預計 {預計人數} 人"
            有活動需要的每一樣設備 → "缺少設備：{教室} 沒有 {缺的設備，用「、」隔開}"
            同時段沒有課程 → "教室衝堂：{時段}，{教室} 已有課程 {課程代號} {課程名稱}"
            同一天同時段沒有別的活動 → "教室衝堂：{時段}，{教室} 已有活動 {活動代號} {活動名稱}"
        活動時段用 activity_schedule 換算，用 time_rules.find_conflicts 比對：
        課程只比星期和節次；活動要同一天才比，而且不和代號相同的活動（修改前的自己）比。
        {時段} 是重疊的那幾節，用 time_rules.slot_text 產生；教室衝堂依節次排序。

    例子（EN201 可坐 60 人、沒有麥克風；星期四第 11、12 節是 CS205 資料結構，在 EN201）：
        classroom_problems(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 20, "讀書會", ["投影機"], ""), "EN202") → []
        classroom_problems(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 80, "讀書會", ["投影機", "麥克風"], ""), "EN201")
        → ["容量不足：EN201 可坐 60 人，活動預計 80 人", "缺少設備：EN201 沒有 麥克風", "教室衝堂：星期四第 b、c 節，EN201 已有課程 CS205 資料結構"]

    對應需求：F4-06
    """
    errors = []
    classroom = db['classrooms'][classroom_id]
    if classroom.capacity < activity.people_limit:
        errors.append(f"容量不足：{classroom_id} 可坐 {classroom.capacity} 人，活動預計 {activity.people_limit} 人")
    missing_equipment = []
    for equipment in activity.equipment:
        if equipment not in classroom.equipment:
            missing_equipment.append(equipment)
    if missing_equipment:
        errors.append(f'缺少設備：{classroom_id} 沒有 {"、".join(missing_equipment)}')
    schedule = activity_schedule(activity.date, activity.start_time, activity.end_time)
    for course in db['courses'].values():
        if course.classroom == classroom_id:
            conflicts = time_rules.find_conflicts(schedule,course.schedule)
            if conflicts:
                for day,periods in conflicts.items():
                    slot = time_rules.slot_text(day, periods)
                    errors.append(f"教室衝堂：{slot}，{classroom_id} 已有課程 {course.course_id} {course.course_name}") 
    
    for other_activity in db["activities"].values():      
        if other_activity.classroom == classroom_id:
           if other_activity.date == activity.date:
               if other_activity.activity_id != activity.activity_id:
                other_schedule = activity_schedule(other_activity.date,other_activity.start_time,other_activity.end_time)       
                conflicts = time_rules.find_conflicts(schedule, other_schedule)
                if conflicts:
                    for day, periods in conflicts.items():
                        slot = time_rules.slot_text(day, periods)
                        errors.append(f"教室衝堂：{slot}，{classroom_id} 已有活動 {other_activity.activity_id} {other_activity.activity_name}")
    return errors


def find_classrooms(db: dict, activity: Activity) -> list[Classroom]:
    """找出所有能給這項活動用的教室。

    參數：
        db：全部資料
        activity：活動，日期和時間要合法（activity.classroom 不用填）

    回傳：
        classroom_problems 是 [] 的教室清單，依教室代號排序；沒有合適的教室時是 []，
        這時對每間教室呼叫 classroom_problems，就能顯示每間教室沒滿足的條件。

    例子（只有 EN202 容量夠、有投影機、那段時間沒人用）：
        find_classrooms(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 20, "讀書會", ["投影機"], "")) → [Classroom("EN202", ...)]
        預計 500 人的活動 → []

    對應需求：F4-07
    """
    result = []
    for classroom in db["classrooms"].values():
        problems = classroom_problems(db,activity,classroom.classroom_id)
        if problems == []:
            result.append(classroom)
    return sorted(result , key=lambda a:a.classroom_id)


def count_signups(db: dict, activity_id: str) -> int:
    """計算一項活動目前的報名人數。

    參數：
        db：全部資料
        activity_id：活動代號

    回傳：
        報名人數

    例子（A002 有 2 人報名）：
        count_signups(db, "A002") → 2

    對應需求：F4-08
    """
    count = 0
    for signup in db["signups"]:
        if signup.activity_id == activity_id:
            count += 1
    return count


def signed_up_activities(db: dict, student_id: str) -> list[Activity]:
    """列出一位學生報名的活動。

    參數：
        db：全部資料
        student_id：學號

    回傳：
        活動清單，依日期、開始時間排序；沒有報名時是 []

    例子（S001 報名了 A002）：
        signed_up_activities(db, "S001") → [Activity("A002", ...)]
        signed_up_activities(db, "S999") → []

    對應需求：F2-02、F3、F4-08
    """
    result = []
    for signup in db["signups"]:
        if signup.student_id == student_id:
            result.append(db["activities"][signup.activity_id])
    return sorted(result, key=lambda a: (a.date, a.start_time))


def sign_up(db: dict, student_id: str, activity_id: str) -> list[str]:
    """學生報名一項活動；有任何錯誤時不報名。

    參數：
        db：全部資料
        student_id：學號
        activity_id：活動代號

    回傳：
        錯誤清單，報名成功時是 []。
        學生或活動不存在時只回報這兩項：
            "找不到學生：{學號}"
            "找不到活動：{活動代號}"
        已報名過時只回報："已報名這項活動：{活動代號}"
        其他條件全部檢查完才回報，時段衝突在前、依節次排序：
            和已選課程重疊 → "衝堂：{時段}，已選課程 {課程代號} {課程名稱}"
            和同一天已報名的活動重疊 → "衝堂：{時段}，已報名活動 {活動代號} {活動名稱}"
            報名人數已達預計人數 → "活動已額滿：{報名人數}/{預計人數}"
        {時段} 是重疊的那幾節，用 time_rules.slot_text 產生，例如 "星期四第 b、c 節"。

    例子（A002 在 2026-11-05 18:30～20:00，已有 20 人報名、預計 20 人；S001 已選 CS205 資料結構，星期四第 11、12 節）：
        sign_up(db, "S001", "A003") → []
        sign_up(db, "S001", "A002") → ["衝堂：星期四第 b、c 節，已選課程 CS205 資料結構", "活動已額滿：20/20"]

    對應需求：F4-08
    """
    errors = []
    conflicts_errors = []
    if student_id not in db['students']:
        errors.append(f"找不到學生：{student_id}")
    if activity_id not in db['activities']:
        errors.append(f"找不到活動：{activity_id}")
    if errors != []:
        return errors
    activity = db["activities"][activity_id]
    for signup in db["signups"]:
        if signup.student_id == student_id and signup.activity_id == activity_id:
            return [f"已報名這項活動：{activity_id}"]
    schedule = activity_schedule(activity.date,activity.start_time,activity.end_time)
    for enrollment in db['enrollments']:
        if student_id == enrollment.student_id:
            course = db["courses"][enrollment.course_id]
            conflicts = time_rules.find_conflicts(schedule, course.schedule)
            if conflicts:
                for day,periods in conflicts.items():
                    slot = time_rules.slot_text(day, periods)
                    conflicts_errors.append((periods[0],f"衝堂：{slot}，已選課程 {course.course_id} {course.course_name}"))
    activities = signed_up_activities(db, student_id) 
    for other_activity in activities:
        other_schedule = activity_schedule(other_activity.date,other_activity.start_time,other_activity.end_time)
        if other_activity.date == activity.date:
            conflicts = time_rules.find_conflicts(schedule, other_schedule)
            if conflicts:
                for day, periods in conflicts.items():
                    slot = time_rules.slot_text(day,periods)
                    conflicts_errors.append((periods[0],f"衝堂：{slot}，已報名活動 {other_activity.activity_id} {other_activity.activity_name}"))
    conflicts_errors = sorted(conflicts_errors, key=lambda x: x[0])
    for error in conflicts_errors:
        errors.append(error[1])
    counts = count_signups(db,activity_id)
    if counts >= activity.people_limit :
        errors.append(f"活動已額滿：{counts}/{activity.people_limit}")
    if errors != []:
        return errors
    db["signups"].append(Signup(student_id, activity_id))
    return []

def drop_activity(db: dict, student_id: str, activity_id: str) -> list[str]:
    """取消一筆活動報名。

    參數：
        db：全部資料
        student_id：學號
        activity_id：活動代號

    回傳：
        錯誤清單，取消成功時是 []。錯誤文字："沒有這筆活動紀錄：{學號} {活動代號}"

    例子（S001 報名了 A002）：
        drop_activity(db, "S001", "A002") → []
        drop_activity(db, "S001", "A999") → ["沒有這筆活動紀錄：S001 A999"]

    對應需求：F4-08
    """
    for signup in db["signups"]:
        if signup.student_id == student_id and signup.activity_id == activity_id:
            db["signups"].remove(signup)
            return []
    return [f"沒有這筆活動紀錄：{student_id} {activity_id}"]