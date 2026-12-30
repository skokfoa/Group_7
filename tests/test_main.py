import main
from data_formats import Activity, Classroom, Course, Signup, Student, empty_db


def test_main_loads_data_dispatches_menu_and_exits(monkeypatch, capsys):
    db = empty_db()
    loaded_dirs = []
    selected_menus = []
    prompts = []
    inputs = iter(["invalid", "1", "2", "3", "4", "5", "6", "7", "0"])

    monkeypatch.setattr(main.save_load, "load_data",
                        lambda directory, problems: loaded_dirs.append(directory) or db)
    for choice, name in (
        ("1", "course"),
        ("2", "student"),
        ("3", "classroom"),
        ("4", "activity"),
        ("5", "enrollment"),
        ("6", "timetable"),
        ("7", "sign_up"),
    ):
        monkeypatch.setattr(
            main,
            {
                "course": "course_menu",
                "student": "student_menu",
                "classroom": "classroom_menu",
                "activity": "activity_menu",
                "enrollment": "enrollment_menu",
                "timetable": "timetable_menu",
                "sign_up": "sign_up_menu",
            }[name],
            lambda selected_db, menu=name: selected_menus.append((menu, selected_db)),
        )
    def fake_input(prompt):
        prompts.append(prompt)
        return next(inputs)

    monkeypatch.setattr("builtins.input", fake_input)

    main.main()

    assert loaded_dirs == [main.DATA_DIR]
    assert selected_menus == [
        ("course", db),
        ("student", db),
        ("classroom", db),
        ("activity", db),
        ("enrollment", db),
        ("timetable", db),
        ("sign_up", db),
    ]
    assert len(prompts) == 9
    capsys.readouterr()


def test_main_routes_student_lookup_and_reports_missing_student(monkeypatch, capsys):
    monkeypatch.setattr(main.save_load, "load_data", lambda *_: empty_db())
    inputs = iter(["2", "4", "S404", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    assert "找不到學生" in capsys.readouterr().out


def test_report_saves_only_successful_changes(monkeypatch, capsys):
    db = empty_db()
    saved = []
    monkeypatch.setattr(main.save_load, "save_data",
                        lambda saved_db, directory: saved.append((saved_db, directory)))

    main.report(db, ["資料錯誤"])
    main.report(db, [])
    main.report(db, main.NOT_DONE)

    output = capsys.readouterr().out
    assert "錯誤：資料錯誤" in output
    assert "完成，已存檔" in output
    assert saved == [(db, main.DATA_DIR)]


def test_activity_lookup_reports_missing_activity(monkeypatch, capsys):
    inputs = iter(["4", "A404"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    db = empty_db()

    main.activity_menu(db)

    assert "找不到活動" in capsys.readouterr().out


def test_input_converters():
    assert main.to_int("12") == 12
    assert main.to_int("abc") == "abc"
    assert main.to_schedule("1:3,4 2:b 1:5") == {
        "1": [3, 4, 5],
        "2": [11],
    }


def test_main_routes_course_filter_menu(monkeypatch, capsys):
    db = empty_db()
    selected = []
    inputs = iter(["9", "0"])

    monkeypatch.setattr(main.save_load, "load_data", lambda *_: db)
    monkeypatch.setattr(
        main,
        "course_filter_menu",
        lambda selected_db: selected.append(selected_db),
    )
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    assert selected == [db]
    assert "9 課程篩選" in capsys.readouterr().out


def test_main_routes_f8_search_comparison_menu(monkeypatch, capsys):
    db = empty_db()
    selected = []
    inputs = iter(["10", "0"])

    monkeypatch.setattr(main.save_load, "load_data", lambda *_: db)
    monkeypatch.setattr(
        main,
        "search_comparison_menu",
        lambda selected_db: selected.append(selected_db),
        raising=False,
    )
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    assert selected == [db]
    assert "10 F8 搜尋演算法比較" in capsys.readouterr().out


def test_f8_search_comparison_menu_calls_f8_report(monkeypatch):
    called = []
    monkeypatch.setattr(
        main.F8_23,
        "main",
        lambda arguments: called.append(arguments) or 0,
    )

    main.search_comparison_menu(empty_db())

    assert called == [[]]


def test_course_filter_menu_prints_candidates_and_errors(monkeypatch, capsys):
    from data_formats import Course

    db = empty_db()
    db["courses"]["A101"] = Course(
        "A101", "必修課", 3, True, "教師", 10, "R101", {"1": [1]},
    )
    db["courses"]["B101"] = Course(
        "B101", "希望課", 2, False, "教師", 10, "R102", {"2": [2]},
    )
    inputs = iter(["B101", "A101", "5", "9", "1:1", "1 2"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.course_filter_menu(db)

    output = capsys.readouterr().out
    assert "B101 希望課 2 學分" in output
    assert "條件可行性問題：" in output
    assert "必修課程在不可上課時段" in output


def test_main_routes_campus_route_menu(monkeypatch, capsys):
    db = empty_db()
    selected = []
    inputs = iter(["11", "0"])

    monkeypatch.setattr(main.save_load, "load_data", lambda *_: db)
    monkeypatch.setattr(main, "campus_route_menu", lambda selected_db: selected.append(selected_db), raising=False)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    assert selected == [db]
    assert "11 F9 校園路徑規劃" in capsys.readouterr().out


def test_campus_route_menu_prints_bfs_and_dijkstra(monkeypatch, capsys):
    buildings = ["A", "B", "C", "D"]
    routes = [["A", "B", 1], ["B", "C", 1], ["C", "D", 1], ["A", "D", 10]]
    inputs = iter(["A", "D"])
    monkeypatch.setattr(main.save_load, "load_campus_map", lambda _: (buildings, routes))
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.campus_route_menu(empty_db())

    out = capsys.readouterr().out
    assert "BFS 最少路線：A → D（1 段路線）" in out
    assert "Dijkstra 最短時間：A → B → C → D（3 分鐘）" in out


def test_campus_route_menu_reports_unreachable(monkeypatch, capsys):
    inputs = iter(["A", "Z"])
    monkeypatch.setattr(main.save_load, "load_campus_map", lambda _: (["A", "B"], [["A", "B", 1]]))
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.campus_route_menu(empty_db())

    assert "找不到從 A 到 Z 的路徑" in capsys.readouterr().out


def run_best_schedule_menu(monkeypatch, check_travel, routes):
    db = empty_db()
    db["classrooms"] = {"R1": Classroom("R1", 30, [], "A"), "R2": Classroom("R2", 30, [], "B")}
    db["courses"] = {
        "C1": Course("C1", "課程一", 3, True, "甲", 30, "R1", {"1": [2]}),
        "C2": Course("C2", "課程二", 3, True, "乙", 30, "R2", {"1": [3]}),
    }
    inputs = iter(["C1 C2", "", "1", "9", "", "", check_travel, ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
    monkeypatch.setattr(main.save_load, "load_campus_map", lambda _directory: (["A", "B"], routes))
    main.best_schedule_menu(db)


def test_best_schedule_menu_marks_schedule_infeasible_with_reason(monkeypatch, capsys):
    run_best_schedule_menu(monkeypatch, "y", [["A", "B", 15]])

    output = capsys.readouterr().out
    assert "沒有符合所有必要條件的課表" in output
    assert "不可行：C1 C2" in output
    assert "休息 10 分鐘，步行需 15 分鐘" in output


def test_best_schedule_menu_reports_skipped_map_routes(monkeypatch, capsys):
    run_best_schedule_menu(monkeypatch, "y", [["A", "B", 5], ["A", "X", 1]])

    output = capsys.readouterr().out
    assert "地圖資料略過：路線的建築物不存在：A-X" in output
    assert "1. C1 C2" in output
    assert "不可行" not in output


def test_best_schedule_menu_without_travel_check_is_unchanged(monkeypatch, capsys):
    run_best_schedule_menu(monkeypatch, "n", [["A", "B", 15]])

    output = capsys.readouterr().out
    assert "1. C1 C2" in output
    assert "不可行" not in output


def test_timetable_menu_shows_signed_up_activities(monkeypatch, capsys):
    db = empty_db()
    db["activities"]["A002"] = Activity(
        "A002", "程式設計讀書會", "2026-11-04", "08:30", "10:00", 20, "讀書會", [], "EN201",
    )
    db["students"]["S002"] = Student("S002", "李小華", "資工二")
    db["signups"].append(Signup("S002", "A002"))
    inputs = iter(["S002", "1"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.timetable_menu(db)

    output = capsys.readouterr().out
    assert output.count("A002") == 3  # 第 1、2 節，加上下方的活動說明
    assert "A002 程式設計讀書會：2026-11-04 08:30～10:00" in output


def test_main_reports_skipped_records_and_keeps_backup(monkeypatch, capsys, tmp_path):
    original = '{"courses": {"CS101": {"course_name": "計算機概論"}}}'
    (tmp_path / "courses.json").write_text(original, encoding="utf-8")
    monkeypatch.setattr(main, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr("builtins.input", lambda _: "0")

    main.main()

    output = capsys.readouterr().out
    assert "CS101" in output
    assert "courses.json.bak1" in output
    assert (tmp_path / "courses.json.bak1").read_text(encoding="utf-8") == original


def test_main_stops_with_message_when_file_is_unreadable(monkeypatch, capsys, tmp_path):
    (tmp_path / "courses.json").write_text("{", encoding="utf-8")
    monkeypatch.setattr(main, "DATA_DIR", str(tmp_path))

    main.main()

    output = capsys.readouterr().out
    assert "courses.json" in output
    assert "請選擇" not in output
    assert (tmp_path / "courses.json").read_text(encoding="utf-8") == "{"


# ---- Final Iteration：跨模組規則


def test_split_items_accepts_common_separators():
    for text in ("投影機,冷氣", "投影機, 冷氣", "投影機，冷氣", " 投影機 、冷氣 ,"):
        assert main.split_items(text) == ["投影機", "冷氣"]
    assert main.split_items("") == []


def test_to_schedule_accepts_full_width_and_merges_repeated_periods():
    assert main.to_schedule("1：3，4 2:b") == {"1": [3, 4], "2": [11]}
    assert main.to_schedule("1:3,3 1:3,4") == {"1": [3, 4]}


def test_required_answer_ignores_case_and_spaces(monkeypatch):
    for answer, expected in (("y", True), ("Y ", True), ("", False), ("n", False)):
        inputs = iter(["課程", "2", answer, "教師", "10", "EN201", "1:1"])
        monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
        assert main.input_course("ZA101").is_required is expected
