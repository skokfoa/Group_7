"""資料檢查：檢查課程、學生、教室、活動資料是否符合規則，一次回報所有錯誤。
只檢查、不修改資料；星期和節次的規則呼叫 time_rules。
"""

from data_formats import Activity, Classroom, Course, Student
import time_rules


def check_course(db: dict, course: Course, is_new: bool) -> list[str]:
    """檢查一門課程，回傳所有錯誤。

    參數：
        db：全部資料
        course：要檢查的課程
        is_new：True 是新增，False 是修改

    回傳：
        錯誤清單，沒有錯誤時是 []。依下列順序檢查：
            課程代號是 2 個英文字母加 3 位數字 → "課程代號格式錯誤：{課程代號}"
            新增時課程代號不能已存在 → "課程代號已存在：{課程代號}"
            修改時課程代號必須存在 → "找不到課程：{課程代號}"
            課程名稱不可空白 → "課程名稱不可空白"
            學分是正整數 → "學分必須為正整數：{學分}"
            人數上限至少為 1 → "人數上限必須至少為 1：{人數上限}"
            教室必須存在 → "找不到教室：{教室}"
            星期是 "1"～"7" → "星期不合法：{星期}"
            節次是 1～12 → "節次不合法：{節次}"
            至少一個時段 → "至少要有一個上課時段"

    例子（db 裡已有教室 EN201、課程 CS102）：
        check_course(db, Course("CS101", "計算機概論", 3, True, "李老師", 60, "EN201", {"1": [1, 2]}), True) → []
        check_course(db, Course("CS102", "演算法", "abc", True, "王老師", 50, "EN201", {"2": [13]}), True) → ["課程代號已存在：CS102", "學分必須為正整數：abc", "節次不合法：13"]

    對應需求：F1-02、F1-03、F1-04、F1-05、資料格式
    """
    errors = []

    ok = True
    if len(course.course_id) != 5:
        ok = False
    else:
        for c in course.course_id[0:2]:
            if c < "A" or c > "Z":
                ok = False
        for c in course.course_id[2:5]:
            if c < "0" or c > "9":
                ok = False
    if not ok:
        errors.append(f"課程代號格式錯誤：{course.course_id}")

    if is_new:
        if course.course_id in db["courses"]:
            errors.append(f"課程代號已存在：{course.course_id}")
    else:
        if course.course_id not in db["courses"]:
            errors.append(f"找不到課程：{course.course_id}")

    if not course.course_name.strip():
        errors.append("課程名稱不可空白")

    if type(course.credit) != int or course.credit <= 0:
        errors.append(f"學分必須為正整數：{course.credit}")

    if type(course.students_limit) != int or course.students_limit < 1:
        errors.append(f"人數上限必須至少為 1：{course.students_limit}")

    if course.classroom not in db["classrooms"]:
        errors.append(f"找不到教室：{course.classroom}")
 
    errors += check_schedule(course.schedule)
 
    has_time = False
    for day in course.schedule:
        if len(course.schedule[day]) > 0:
            has_time = True
    if not has_time:
        errors.append("至少要有一個上課時段")
 
    return errors


def check_schedule(schedule: dict[str, list[int]]) -> list[str]:
    """檢查時段的星期和節次；課程時段和使用者輸入的不可上課時段共用。

    參數：
        schedule：時段，格式和 Course.schedule 相同

    回傳：
        錯誤清單，沒有錯誤時是 []；先列出星期，再列出節次：
            星期是 "1"～"7" → "星期不合法：{星期}"
            節次是 1～12 → "節次不合法：{節次}"

    例子：
        check_schedule({"8": [1], "1": [13]}) → ["星期不合法：8", "節次不合法：13"]

    對應需求：F1-05
    """
    errors = []
    for day in schedule:
        if type(day) != str or not time_rules.is_valid_day(day):
            errors.append(f"星期不合法：{day}")
    for periods in schedule.values():
        for period in periods:
            if type(period) != int or not time_rules.is_valid_period(period):
                errors.append(f"節次不合法：{period}")
    return errors


def check_student(db: dict, student: Student, is_new: bool) -> list[str]:
    """檢查一位學生，回傳所有錯誤。

    參數：
        db：全部資料
        student：要檢查的學生
        is_new：True 是新增，False 是修改

    回傳：
        錯誤清單，沒有錯誤時是 []。依下列順序檢查：
            學號是 S 加 3 位數字 → "學號格式錯誤：{學號}"
            新增時學號不能已存在 → "學號已存在：{學號}"
            修改時學號必須存在 → "找不到學生：{學號}"
            姓名不可空白 → "姓名不可空白"
            學分上限是正整數 → "學分上限必須為正整數：{學分上限}"

    例子：
        check_student(db, Student("S001", "王小明", "資工一"), True) → []
        check_student(db, Student("S01", "王小明", "資工一"), True) → ["學號格式錯誤：S01"]

    對應需求：F1-02、F1-03
    """
    errors = []
 
    ok = True
    if len(student.student_id) != 4 or student.student_id[0] != "S":
        ok = False
    else:
        for c in student.student_id[1:4]:
            if c < "0" or c > "9":
                ok = False
    if not ok:
        errors.append(f"學號格式錯誤：{student.student_id}")
 
    if is_new:
        if student.student_id in db["students"]:
            errors.append(f"學號已存在：{student.student_id}")
    else:
        if student.student_id not in db["students"]:
            errors.append(f"找不到學生：{student.student_id}")

    if not student.name.strip():
        errors.append("姓名不可空白")

    if type(student.credit_limit) != int or student.credit_limit <= 0:
        errors.append(f"學分上限必須為正整數：{student.credit_limit}")
 
    return errors


def check_classroom(db: dict, classroom: Classroom, is_new: bool) -> list[str]:
    """檢查一間教室，回傳所有錯誤。

    參數：
        db：全部資料
        classroom：要檢查的教室
        is_new：True 是新增，False 是修改

    回傳：
        錯誤清單，沒有錯誤時是 []。依下列順序檢查：
            教室代號是 2 個英文字母加 3 位數字 → "教室代號格式錯誤：{教室代號}"
            新增時教室代號不能已存在 → "教室代號已存在：{教室代號}"
            修改時教室代號必須存在 → "找不到教室：{教室代號}"
            容量至少為 1 → "容量必須至少為 1：{容量}"

    例子（db 裡已有教室 EN201）：
        check_classroom(db, Classroom("EN202", 40, ["投影機"], "綜合科館"), True) → []
        check_classroom(db, Classroom("EN201", 0, [], "綜合科館"), True) → ["教室代號已存在：EN201", "容量必須至少為 1：0"]

    對應需求：F1-02、F1-03、資料格式
    """
    errors = []
 
    ok = True
    if len(classroom.classroom_id) != 5:
        ok = False
    else:
        for c in classroom.classroom_id[0:2]:
            if c < "A" or c > "Z":
                ok = False
        for c in classroom.classroom_id[2:5]:
            if c < "0" or c > "9":
                ok = False
    if not ok:
        errors.append(f"教室代號格式錯誤：{classroom.classroom_id}")
 
    if is_new:
        if classroom.classroom_id in db["classrooms"]:
            errors.append(f"教室代號已存在：{classroom.classroom_id}")
    else:
        if classroom.classroom_id not in db["classrooms"]:
            errors.append(f"找不到教室：{classroom.classroom_id}")
 
    if type(classroom.capacity) != int or classroom.capacity < 1:
        errors.append(f"容量必須至少為 1：{classroom.capacity}")
 
    return errors


def check_activity(db: dict, activity: Activity, is_new: bool) -> list[str]:
    """檢查一項活動的資料，回傳所有錯誤。教室合不合用另外由 manage_activities.classroom_problems 檢查。

    參數：
        db：全部資料
        activity：要檢查的活動
        is_new：True 是新增，False 是修改

    回傳：
        錯誤清單，沒有錯誤時是 []。依下列順序檢查：
            活動代號是 A 加 3 位數字 → "活動代號格式錯誤：{活動代號}"
            新增時活動代號不能已存在 → "活動代號已存在：{活動代號}"
            修改時活動代號必須存在 → "找不到活動：{活動代號}"
            活動名稱不可空白 → "活動名稱不可空白"
            日期是 YYYY-MM-DD，而且是存在的日期 → "日期不合法：{日期}"
            開始、結束時間是 HH:MM，都在 08:10～20:00 之間，且開始早於結束 → "活動時間不合法：{開始時間}～{結束時間}"
            預計人數至少為 1 → "預計人數必須至少為 1：{預計人數}"
            活動類型是講座、社團、讀書會、比賽、其他之一 → "活動類型不合法：{活動類型}"
            教室必須存在 → "找不到教室：{教室}"

    例子（db 裡已有教室 EN201、活動 A001）：
        check_activity(db, Activity("A002", "程式設計讀書會", "2026-11-05", "18:30", "20:00", 20, "讀書會", ["投影機"], "EN201"), True) → []
        check_activity(db, Activity("A001", "期中說明會", "2026-11-31", "21:00", "22:00", 0, "講座", [], "EN201"), True) → ["活動代號已存在：A001", "日期不合法：2026-11-31", "活動時間不合法：21:00～22:00", "預計人數必須至少為 1：0"]

    對應需求：F4-02、F4-03、F4-04
    """
    errors = []

    ok = True
    if len(activity.activity_id) != 4 or activity.activity_id[0] != "A":
        ok = False
    else:
        for char in activity.activity_id[1:4]:
            if char < "0" or char > "9":
                ok = False
    if not ok:
        errors.append(f"活動代號格式錯誤：{activity.activity_id}")

    if is_new:
        if activity.activity_id in db["activities"]:
            errors.append(f"活動代號已存在：{activity.activity_id}")
    else:
        if activity.activity_id not in db["activities"]:
            errors.append(f"找不到活動：{activity.activity_id}")

    if not activity.activity_name.strip():
        errors.append("活動名稱不可空白")

    ok = True
    try:
        if len(activity.date) != 10:
            ok = False
        elif activity.date[4] != "-" or activity.date[7] != "-":
            ok = False
        else:
            for position in range(0, 10):
                if position == 4 or position == 7: continue
                if activity.date[position] < "0" or activity.date[position] > "9":
                    ok = False

        if ok:
            year = int(activity.date[0:4])
            month = int(activity.date[5:7])
            day = int(activity.date[8:10])
            month_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

            if year % 400 == 0 or (year % 4 == 0 and year % 100 != 0):
                month_days[1] = 29

            if year < 1 or month < 1 or month > 12:
                ok = False
            elif day < 1 or day > month_days[month - 1]:
                ok = False
    except:
        ok = False

    if not ok:
        errors.append(f"日期不合法：{activity.date}")

    ok = True
    try:
        if len(activity.start_time) != 5 or len(activity.end_time) != 5:
            ok = False
        elif activity.start_time[2] != ":" or activity.end_time[2] != ":":
            ok = False
        else:
            start_hour = int(activity.start_time[0:2])
            start_minute = int(activity.start_time[3:5])
            end_hour = int(activity.end_time[0:2])
            end_minute = int(activity.end_time[3:5])

            if start_hour < 0 or start_hour > 23 or start_minute < 0 or start_minute > 59:
                ok = False
            if end_hour < 0 or end_hour > 23 or end_minute < 0 or end_minute > 59:
                ok = False

            start = start_hour * 60 + start_minute
            end = end_hour * 60 + end_minute
            if start < 8 * 60 + 10 or start > 20 * 60:
                ok = False
            if end < 8 * 60 + 10 or end > 20 * 60:
                ok = False
            if start >= end:
                ok = False
    except:
        ok = False
    if not ok:
        errors.append(f"活動時間不合法：{activity.start_time}～{activity.end_time}")

    if type(activity.people_limit) != int or activity.people_limit < 1:
        errors.append(f"預計人數必須至少為 1：{activity.people_limit}")

    types = ["講座", "社團", "讀書會", "比賽", "其他"]
    if activity.activity_type not in types:
        errors.append(f"活動類型不合法：{activity.activity_type}")

    if activity.classroom not in db["classrooms"]:
        errors.append(f"找不到教室：{activity.classroom}")

    return errors
