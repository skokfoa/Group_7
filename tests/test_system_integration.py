"""Iteration 6B：F1～F11 整合測試。透過主選單操作，資料存到暫存資料夾，不會改到 data/。"""

import shutil
from pathlib import Path

import pytest

import enroll
import main
import manage_activities
import save_load

SOURCE = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """把正式資料複製到暫存資料夾，並讓主程式改用這個資料夾。"""
    target = tmp_path / "data"
    shutil.copytree(SOURCE, target)
    monkeypatch.setattr(main, "DATA_DIR", str(target))
    return str(target)


@pytest.fixture
def menu(data_dir, monkeypatch, capsys):
    """啟動主程式、依序輸入答案後離開，回傳畫面文字；答案必須剛好用完。"""
    def play(*answers):
        inputs = iter([*answers, "0"])
        monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
        main.main()
        assert next(inputs, None) is None
        return capsys.readouterr().out
    return play


COURSE = ["ZA101", "整合測試", "2", "", "測試教師", "20", "BN101", "7:3,4"]
STUDENT = ["S901", "25", "測試學生", "資工一"]


def test_whole_student_workflow_survives_restart(menu, data_dir):
    """F1 新增 → F2 加選 → F4 報名 → F3 課表 → F6 重新啟動 → F5、F7、F10。"""
    assert "完成，已存檔" in menu("1", "1", *COURSE)
    assert "完成，已存檔" in menu("2", "1", *STUDENT)
    assert "選課結果：成功" in menu("5", "1", "S901", "ZA101")
    assert "完成:已存檔" in menu("7", "1", "S901", "A002")

    # 每次 menu 都重新啟動並載入檔案，所以以下同時檢查 F6
    output = menu("6", "S901", "1")
    assert output.count("ZA101") == 2 and "A002" in output
    db = save_load.load_data(data_dir)
    assert [course.course_id for course in enroll.enrolled_courses(db, "S901")] == ["ZA101"]
    assert [item.activity_id for item in manage_activities.signed_up_activities(db, "S901")] == ["A002"]

    assert "ZA101 整合測試 2 學分" in menu("9", "ZA101", "", "0", "25", "", "7")
    assert "1. LS101 ZA101｜5 學分" in menu("8", "LS101 ZA101", "", "5", "5", "", "", "y", "")
    output = menu("12", "1", "S901", "ZA101", "", "", "", "", "y")
    assert "課程已額滿：20/20" in output and "放棄 ZA101" in output


def test_menu_changes_are_saved_only_in_the_selected_folder(menu, data_dir):
    before = {path.name: path.read_bytes() for path in SOURCE.iterdir()}
    menu("7", "1", "S001", "A002")
    assert manage_activities.count_signups(save_load.load_data(data_dir), "A002") == 2
    menu("7", "2", "S001", "A002")
    assert manage_activities.count_signups(save_load.load_data(data_dir), "A002") == 1
    assert {path.name: path.read_bytes() for path in SOURCE.iterdir()} == before


def test_deleted_student_leaves_no_records_after_restart(menu, data_dir):
    assert "完成，已存檔" in menu("2", "3", "S002")
    assert "警告" not in menu()
    db = save_load.load_data(data_dir)
    assert all(item.student_id != "S002" for item in db["enrollments"] + db["signups"])


def test_replanned_schedule_can_be_applied_through_enrollment_menu(menu, data_dir):
    """F10 的第一組方案（放棄 FX100、新增 CS101）可以照 F2 實際操作。"""
    assert "1. 保留 LS101｜放棄 FX100｜新增 CS101" in menu("12", "1", "S002", "FX100", "", "", "", "", "y")
    menu("5", "2", "S002", "FX100")
    assert "選課結果：成功" in menu("5", "1", "S002", "CS101")
    db = save_load.load_data(data_dir)
    assert [course.course_id for course in enroll.enrolled_courses(db, "S002")] == ["CS101", "LS101"]


@pytest.mark.parametrize("answers, expected", [
    (["6", "S999"], "錯誤：找不到學生：S999"),
    (["5", "3", "S999"], "錯誤：找不到學生：S999"),
    (["7", "3", "S999"], "錯誤：找不到學生：S999"),
    (["6", "S001", "2", "", "x", ""], "錯誤：節次不合法：x"),
    (["6", "S001", "2", "8", "", ""], "錯誤：星期不合法：8"),
    (["6", "S001", "2", "7", "", ""], "沒有符合的課程或活動"),
    (["6", "S001", "3", "5", "1", "4", "0"], "錯誤：至少連續節數必須是正整數：0"),
    (["6", "S001", "3", "1", "9", "1", "2"], "錯誤：節次範圍不合法：9～1"),
    (["9", "", "", "0", "9", "8:1", ""], "錯誤：星期不合法：8"),
    (["9", "", "", "0", "9", "1:x", ""], "錯誤：節次不合法：x"),
    (["9", "", "", "0", "9", "", "9"], "錯誤：星期不合法：9"),
    (["9", "FX100", "", "0", "9", "2:1", ""], "FX100 投資理財概論：已額滿 15/15；不可上課時段：星期二第 1 節"),
    (["8", "LS101", "ZZ999", "0", "9", "", "", "", ""], "錯誤：找不到課程：ZZ999"),
    (["8", "LS101", "CS101", "9", "3", "", "", "", ""], "錯誤：最低學分大於最高學分：9 > 3"),
    (["8", "LS101", "CS101", "0", "9", "1:x", "", "", ""], "錯誤：節次不合法：x"),
    (["12", "2", "CS101", "2:4,5", "y", "S005", "", "", "", ""], "受影響的學生：S005"),
])
def test_menu_explains_input_problems(menu, answers, expected):
    assert expected in menu(*answers)


def test_find_classroom_menu_lists_rooms_or_reasons(menu):
    base = ["4", "6", "2026-11-05", "18:30", "20:00"]
    output = menu(*base, "20", "")
    assert "可使用的教室" in output and "AN101" in output
    output = menu(*base, "500", "麥克風")
    assert "沒有合適的教室" in output
    assert "容量不足：AN101 可坐 35 人，活動預計 500 人" in output
    assert "錯誤：日期不合法：2026-13-05" in menu("4", "6", "2026-13-05", "18:30", "20:00", "20", "")
