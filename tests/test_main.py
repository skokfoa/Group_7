import main
from data_formats import empty_db


def test_main_loads_data_dispatches_menu_and_exits(monkeypatch, capsys):
    db = empty_db()
    loaded_dirs = []
    selected_menus = []
    prompts = []
    inputs = iter(["invalid", "1", "2", "3", "4", "5", "6", "7", "0"])

    monkeypatch.setattr(main.save_load, "load_data",
                        lambda directory: loaded_dirs.append(directory) or db)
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
    monkeypatch.setattr(main.save_load, "load_data", lambda _: empty_db())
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

    monkeypatch.setattr(main.save_load, "load_data", lambda _: db)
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

    monkeypatch.setattr(main.save_load, "load_data", lambda _: db)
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

    monkeypatch.setattr(main.save_load, "load_data", lambda _: db)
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
