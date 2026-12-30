"""存檔與載入：data/ 的 JSON 檔和 db 互相轉換，是唯一會讀寫檔案的地方。"""

import json
from collections.abc import Callable
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any, get_args, get_origin

import data_checks
import data_formats


def _read_json(data_dir: str, key: str, empty: dict | list) -> Any:
    """讀取 data_dir/{key}.json 裡 key 的內容。

    參數：
        data_dir：資料夾路徑
        key：檔名（不含 .json），也是檔案最外層的欄位名稱，例如 "courses"
        empty：檔案不存在時的內容，{} 或 []；檔案內容也必須是同一種型別

    回傳：
        檔案內容。整個檔案讀不出來時 raise ValueError，不當成沒有資料，避免之後存檔蓋掉原檔

    對應需求：F6
    """
    path = Path(data_dir) / f"{key}.json"
    if not path.exists():
        return empty
    try:
        with open(path, encoding="utf-8") as file:
            content = json.load(file)
    except ValueError as error:  # JSON 格式錯誤或不是 UTF-8
        raise ValueError(f"{path.name} 不是正確的 JSON 檔：{error}") from error
    if not isinstance(content, dict) or type(content.get(key)) is not type(empty):
        raise ValueError(f"{path.name} 的最外層缺少 {key}，或 {key} 的格式不對")
    return content[key]


def _type_errors(record: Any) -> list[str]:
    """檢查一筆資料每個欄位的型別是否和 data_formats 的定義相同。

    參數：
        record：Course、Student 等資料物件

    回傳：
        錯誤清單，沒有錯誤時是 []

    對應需求：F6
    """
    errors = []
    for field in fields(record):
        value = getattr(record, field.name)
        expected: Any = get_origin(field.type) or field.type
        ok = type(value) is expected
        if ok and expected is list:
            ok = all(type(item) is get_args(field.type)[0] for item in value)
        if not ok:
            errors.append(f"{field.name} 的內容不對：{value}")
    return errors


def _load_records(data_dir: str, key: str, make: Any, check: Callable, db: dict, problems: list) -> None:
    """載入一種有代號的資料（課程、學生、教室、活動）到 db[key]，壞的那一筆跳過並記到 problems。

    參數：
        data_dir：資料夾路徑
        key：資料種類，例如 "courses"
        make：data_formats 的類別，第一個欄位是代號
        check：data_checks 的檢查函式
        db：要放入資料的 db
        problems：跳過的資料，格式和 load_data 的 problems 相同

    回傳：
        無

    對應需求：F6
    """
    id_name = fields(make)[0].name
    record: Any = None
    for record_id, info in _read_json(data_dir, key, {}).items():
        try:
            record = make(**{id_name: record_id}, **info)
            errors = _type_errors(record) or check(db, record, True)
        except TypeError:
            errors = ["欄位不對（少了、多了、打錯欄位或格式不對）"]
        # 教室不存在或名稱空白的資料仍然載入，讓使用者能在選單裡修改
        editable = ("找不到教室", "課程名稱不可空白", "姓名不可空白", "活動名稱不可空白")
        errors = [error for error in errors if not error.startswith(editable)]
        if errors:
            problems.append((f"{key}.json", f"{record_id}：{'；'.join(errors)}"))
        else:
            db[key][record_id] = record


def _load_links(data_dir: str, key: str, make: Any, target: str, db: dict, problems: list) -> None:
    """載入一種紀錄（選課、報名）到 db[key]，壞的或指到不存在資料的那一筆跳過並記到 problems。

    參數：
        data_dir：資料夾路徑
        key：紀錄種類，"enrollments" 或 "signups"
        make：data_formats 的類別，欄位依序是學號、課程或活動代號
        target：第二個欄位指到的資料種類，"courses" 或 "activities"
        db：已載入學生、課程、活動的 db
        problems：跳過的資料，格式和 load_data 的 problems 相同

    回傳：
        無

    對應需求：F6
    """
    target_name = fields(make)[1].name
    record: Any = None
    for number, info in enumerate(_read_json(data_dir, key, []), start=1):
        try:
            record = make(**info)
            errors = _type_errors(record)
        except TypeError:
            errors = ["欄位不對（少了、多了、打錯欄位或格式不對）"]
        else:
            if not errors and record.student_id not in db["students"]:
                errors.append(f"找不到學生 {record.student_id}")
            if not errors and getattr(record, target_name) not in db[target]:
                errors.append(f"找不到{'課程' if target == 'courses' else '活動'} {getattr(record, target_name)}")
        if errors:
            problems.append((f"{key}.json", f"第 {number} 筆：{'；'.join(errors)}"))
        else:
            db[key].append(record)


def load_data(data_dir: str, problems: list[tuple[str, str]] | None = None) -> dict:
    """讀取 data_dir 裡的六個 JSON 檔，組成 db。

    參數：
        data_dir：資料夾路徑，例如 "data"
        problems：有給時，把跳過的資料依序加進這個清單，格式是 (檔名, 哪一筆和原因)

    回傳：
        db。檔案不存在時當作沒有資料。
        單筆資料欄位不對（少了、多了、打錯欄位或內容不合規則）時跳過那一筆，其他照常載入；
        選課、報名紀錄指到不存在的學生、課程或活動時也跳過。
        整個檔案不是正確的 JSON 時 raise ValueError，不當成沒有資料。

    例子：
        db = load_data("data")
        courses.json 裡有一門課少了 credit → 那門課不載入，其他課程照常載入

    對應需求：F6
    """
    if problems is None:
        problems = []
    db = data_formats.empty_db()
    _load_records(data_dir, "courses", data_formats.Course, data_checks.check_course, db, problems)
    _load_records(data_dir, "students", data_formats.Student, data_checks.check_student, db, problems)
    _load_records(data_dir, "classrooms", data_formats.Classroom, data_checks.check_classroom, db, problems)
    _load_records(data_dir, "activities", data_formats.Activity, data_checks.check_activity, db, problems)
    _load_links(data_dir, "enrollments", data_formats.Enrollment, "courses", db, problems)
    _load_links(data_dir, "signups", data_formats.Signup, "activities", db, problems)
    return db


def backup_files(data_dir: str, filenames: list[str]) -> list[str]:
    """把檔案各複製一份成 {檔名}.bak1、.bak2…，不會蓋掉舊的備份；已有內容相同的備份時不再複製。

    參數：
        data_dir：資料夾路徑
        filenames：要備份的檔名

    回傳：
        每個檔案目前內容所在的備份檔名，順序和 filenames 相同

    例子：
        backup_files("data", ["courses.json"]) → ["courses.json.bak1"]
        內容沒變再呼叫一次 → ["courses.json.bak1"]，不會多出 .bak2

    對應需求：F6
    """
    backups = []
    for filename in filenames:
        content = (Path(data_dir) / filename).read_bytes()
        number = 1
        backup = Path(data_dir) / f"{filename}.bak{number}"
        while backup.exists() and backup.read_bytes() != content:
            number += 1
            backup = Path(data_dir) / f"{filename}.bak{number}"
        if not backup.exists():
            backup.write_bytes(content)
        backups.append(backup.name)
    return backups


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
