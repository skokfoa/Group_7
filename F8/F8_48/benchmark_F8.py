from F8 import brute_force, backtracking
import random


def generate_courses(n):
    courses = {}

    for i in range(n):
        courses[f"C{i+1}"] = {
            "credit": random.randint(1, 3),
            "schedule": set(random.sample(range(1, 31), 2))
        }

    return courses
def benchmark(n, min_credit, max_credit):
    courses = generate_courses(n)

    bf = brute_force(courses, min_credit, max_credit)
    bt = backtracking(courses, min_credit, max_credit)

    # 確認兩種演算法的結果完全一致
    assert sorted(bf["solutions"]) == sorted(bt["solutions"])

    print(f"課程數量：{n}")
    print(f"學分限制：{min_credit} ~ {max_credit}")

    print("Brute Force:")
    print(f"搜尋節點：{bf['nodes']}")
    print(f"執行時間：{bf['elapsed_time']:.6f} 秒")
    print(f"合法解數量：{bf['solution_count']}")

    print("Backtracking:")
    print(f"搜尋節點：{bt['nodes']}")
    print(f"執行時間：{bt['elapsed_time']:.6f} 秒")
    print(f"合法解數量：{bt['solution_count']}")

    print("-" * 40)
if __name__ == "__main__":
    random.seed(42)

    for n in [8, 12, 16]:
        benchmark(n, 6, 12)