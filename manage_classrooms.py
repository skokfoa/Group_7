"""
教室管理：教室的新增、修改、刪除和查詢。
新增、修改前用 data_checks 檢查；不 print、不讀寫檔案。
"""

from data_formats import Classroom
import data_checks
import manage_activities
import manage_courses
# 改：拿掉 import save_load，以及 add_classroom、update_classroom、delete_classroom 裡的 save_load.save_data(db,"data")。
# 存檔由 main.py 負責，manage 只改 db；不然跑 pytest 會把測試用的資料寫進 data/。

def add_classroom(db: dict, classroom: Classroom) -> list[str]:
    """新增一間教室；有錯誤時不新增。

    參數：
        db：全部資料
        classroom：要新增的教室

    回傳：
        data_checks.check_classroom 的錯誤清單；沒有錯誤時新增成功，回傳 []

    例子：
        add_classroom(db, Classroom("EN201", 60, ["投影機"], "綜合科館")) → []
        再新增一次 EN201 → ["教室代號已存在：EN201"]

    對應需求：F1-01
    """
    Checked_Classroom = data_checks.check_classroom(db,classroom,is_new=True)
    if len(Checked_Classroom) == 0:
        db["classrooms"][classroom.classroom_id]=classroom
    return Checked_Classroom



def update_classroom(db: dict, classroom: Classroom) -> list[str]:
    """修改一間教室，用新資料取代同代號的舊資料；有錯誤時不修改。

    參數：
        db：全部資料
        classroom：修改後的教室

    回傳：
        data_checks.check_classroom 的錯誤清單；沒有錯誤時再檢查使用這間教室的課程和活動，
        容量或設備不夠時列出原因。都沒有問題時修改成功，回傳 []

    例子：
        update_classroom(db, Classroom("EN201", 80, ["投影機"], "綜合科館")) → []
        update_classroom(db, Classroom("EN999", 30, [], "綜合科館")) → ["找不到教室：EN999"]

    對應需求：F1-01
    """
    errors = data_checks.check_classroom(db, classroom, is_new=False)
    if errors:
        return errors
    changed = db | {"classrooms": db["classrooms"] | {classroom.classroom_id: classroom}}
    for course in db["courses"].values():
        if course.classroom == classroom.classroom_id:
            for problem in manage_courses.capacity_problems(changed, course):
                errors.append(f"課程 {course.course_id} {course.course_name}：{problem}")
    for activity in db["activities"].values():
        if activity.classroom == classroom.classroom_id:
            for problem in manage_activities.classroom_problems(changed, activity, classroom.classroom_id):
                errors.append(f"活動 {activity.activity_id} {activity.activity_name}：{problem}")
    if not errors:
        db["classrooms"][classroom.classroom_id] = classroom
    return errors



def delete_classroom(db: dict, classroom_id: str) -> list[str]:
    """刪除一間教室；還有課程或活動使用時不刪除。

    參數：
        db：全部資料
        classroom_id：教室代號

    回傳：
        錯誤清單，刪除成功時是 []。錯誤文字：
            "找不到教室：{教室代號}"
            "{教室代號} 還有課程使用，不能刪除"
            "{教室代號} 還有活動使用，不能刪除"

    例子（EN201 有課程使用、EN202 沒有）：
        delete_classroom(db, "EN202") → []
        delete_classroom(db, "EN201") → ["EN201 還有課程使用，不能刪除"]

    對應需求：F1-01
    """
    if classroom_id not in db["classrooms"]:
        return [f"找不到教室：{classroom_id}"]
    Course_List = list(db["courses"].keys())
    for course in Course_List:
        
        if classroom_id == db["courses"][course].classroom:
            return [f"{classroom_id} 還有課程使用，不能刪除"]
    if any(activity.classroom == classroom_id for activity in db["activities"].values()):
        return [f"{classroom_id} 還有活動使用，不能刪除"]
    del db["classrooms"][classroom_id]
    return []


def get_classroom(db: dict, classroom_id: str) -> Classroom | None:
    """用教室代號查一間教室。

    參數：
        db：全部資料
        classroom_id：教室代號

    回傳：
        找到時回傳 Classroom，找不到時回傳 None

    例子：
        get_classroom(db, "EN201") → Classroom("EN201", 60, ["投影機"], "綜合科館")
        get_classroom(db, "EN999") → None

    對應需求：F1-01
    """
    if classroom_id in db["classrooms"]:
        return Classroom(classroom_id,
                         db["classrooms"][classroom_id].capacity,
                         db["classrooms"][classroom_id].equipment,
                         db["classrooms"][classroom_id].building)
    else:
        return None

