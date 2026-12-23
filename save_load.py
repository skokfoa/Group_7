"""存檔與載入：data/ 的 JSON 檔和 db 互相轉換，是唯一會讀寫檔案的地方。"""

import json
from pathlib import Path
from dataclasses import asdict
import data_formats


def load_data(data_dir: str) -> dict:
    """讀取 data_dir 裡的六個 JSON 檔，組成 db。

    參數：
        data_dir：資料夾路徑，例如 "data"

    回傳：
        db。檔案不存在時當作沒有資料。
        單筆資料欄位不對（少了、多了或打錯欄位）時跳過那一筆，其他照常載入；
        選課、報名紀錄指到不存在的學生、課程或活動時也跳過。

    例子：
        db = load_data("data")
        courses.json 裡有一門課少了 credit → 那門課不載入，其他課程照常載入

    對應需求：F6
    """
    db = data_formats.empty_db()

    course_path = Path(data_dir) / "courses.json"
    with open(course_path, encoding="utf-8") as file:
        course_data = json.load(file)

    for course_id, course_info in course_data["courses"].items():
        course = data_formats.Course(
            course_id=course_id,
            **course_info
        )
        db["courses"][course_id] = course

    student_path = Path(data_dir) / "students.json"
    with open(student_path, encoding="utf-8") as file:
        student_data = json.load(file)

    for student_id, student_info in student_data["students"].items():
        student = data_formats.Student(
            student_id=student_id,
            **student_info
        )
        db["students"][student_id] = student

    classroom_path = Path(data_dir) / "classrooms.json"
    with open(classroom_path, encoding="utf-8") as file:
        classroom_data = json.load(file)

    for classroom_id, classroom_info in classroom_data["classrooms"].items():
        classroom = data_formats.Classroom(
            classroom_id=classroom_id,
            **classroom_info
        )
        db["classrooms"][classroom_id] = classroom

    enrollment_path = Path(data_dir) / "enrollments.json"
    with open(enrollment_path, encoding="utf-8") as file:
        enrollment_data = json.load(file)

    for enrollment_info in enrollment_data["enrollments"]:
        enrollment = data_formats.Enrollment(**enrollment_info)
        db["enrollments"].append(enrollment)

    activity_path = Path(data_dir) / "activities.json"
    with open(activity_path, encoding="utf-8") as file:
        activity_data = json.load(file)

    for activity_id, activity_info in activity_data["activities"].items():
        activity = data_formats.Activity(
            activity_id=activity_id,
            **activity_info
        )
        db["activities"][activity_id] = activity
#--------------------------------------------------------------------------------
    signup_path = Path(data_dir) / "signups.json"
    with open(signup_path, encoding="utf-8") as file:
        signup_data = json.load(file)

    for signup_info in signup_data["signups"]:
        signup = data_formats.Signup(**signup_info)
        db["signups"].append(signup)

    return db


def save_data(db: dict, data_dir: str) -> None:
    """把 db 寫進 data_dir 的六個 JSON 檔。

    參數：
        db：全部資料
        data_dir：資料夾路徑，例如 "data"

    回傳：
        無

    例子：
        save_data(db, "data") 之後 load_data("data") → 得到和 db 一樣的資料

    對應需求：F6
    """
    folder = Path(data_dir)
    folder.mkdir(parents=True, exist_ok=True)

    courses = {}
    for course_id, course in db["courses"].items():
        course_info = asdict(course)
        course_info.pop("course_id")
        courses[course_id] = course_info

    students = {}
    for student_id, student in db["students"].items():
        student_info = asdict(student)
        student_info.pop("student_id")
        students[student_id] = student_info

    classrooms = {}
    for classroom_id, classroom in db["classrooms"].items():
        classroom_info = asdict(classroom)
        classroom_info.pop("classroom_id")
        classrooms[classroom_id] = classroom_info

    enrollments = []
    for enrollment in db["enrollments"]:
        enrollments.append(asdict(enrollment))

    activities = {}
    for activity_id, activity in db["activities"].items():
        activity_info = asdict(activity)
        activity_info.pop("activity_id")
        activities[activity_id] = activity_info

    signups = []
    for signup in db["signups"]:
        signups.append(asdict(signup))

    files = {
        "courses.json": {"courses": courses},
        "students.json": {"students": students},
        "classrooms.json": {"classrooms": classrooms},
        "enrollments.json": {"enrollments": enrollments},
        "activities.json": {"activities": activities},
        "signups.json": {"signups": signups}
    }

    for filename, content in files.items():
        with open(folder / filename, "w", encoding="utf-8") as file:
            json.dump(content, file, ensure_ascii=False, indent=4)


def load_campus_map(data_dir: str) -> tuple[list[str], list[list]]:
    """讀取 data_dir/campus_map.json 的校園地圖。

    參數：
        data_dir：資料夾路徑，例如 "data"

    回傳：
        (建築物清單, 路線清單)；路線格式為 [建築物, 建築物, 步行分鐘]。
        檔案不存在時回傳 ([], [])。建築物不是字串、路線不是三個值的清單時跳過那一筆，
        其他照常載入；路線內容是否合理由 campus_map.build_graph 檢查。

    例子：
        buildings, routes = load_campus_map("data")

    對應需求：F9-01、F6
    """
    path = Path(data_dir) / "campus_map.json"
    if not path.exists():
        return [], []
    with open(path, encoding="utf-8") as file:
        data = json.load(file)

    buildings = [name for name in data.get("buildings", []) if isinstance(name, str)]
    routes = [
        list(route)
        for route in data.get("routes", [])
        if isinstance(route, list) and len(route) == 3
    ]
    return buildings, routes
