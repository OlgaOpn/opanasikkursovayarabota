"""Измерение покрытия кода тестами без внешних пакетов (Python 3.12+, sys.monitoring).

Запуск:  python -m scripts.coverage_lite [аргументы pytest]
Если установлен pytest-cov, можно использовать стандартно:  pytest --cov=app --cov-report=term-missing
"""
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = str(ROOT / "app")
mon = sys.monitoring
TOOL = mon.COVERAGE_ID
hits: dict[str, set[int]] = defaultdict(set)


def on_line(code, line):
    if code.co_filename.startswith(APP_DIR):
        hits[code.co_filename].add(line)
    return mon.DISABLE


def executable_lines(path: Path) -> set[int]:
    lines: set[int] = set()

    def walk(code):
        for _, _, line in code.co_lines():
            if line:
                lines.add(line)
        for const in code.co_consts:
            if hasattr(const, "co_lines"):
                walk(const)

    walk(compile(path.read_text(encoding="utf-8"), str(path), "exec"))
    return lines


def main() -> int:
    mon.use_tool_id(TOOL, "coverage-lite")
    mon.register_callback(TOOL, mon.events.LINE, on_line)
    mon.set_events(TOOL, mon.events.LINE)
    import pytest
    code = pytest.main(sys.argv[1:] or ["tests", "-q", "-p", "no:cacheprovider"])
    mon.set_events(TOOL, 0)
    mon.free_tool_id(TOOL)

    total_exec = total_hit = 0
    print(f"\n{'Модуль':40} {'Строк':>6} {'Выполн.':>8} {'Покрытие':>9}")
    for path in sorted(Path(APP_DIR).rglob("*.py")):
        ex = executable_lines(path)
        hit = ex & hits.get(str(path), set())
        total_exec += len(ex)
        total_hit += len(hit)
        pct = 100 * len(hit) / len(ex) if ex else 100
        print(f"{str(path.relative_to(ROOT)):40} {len(ex):6} {len(hit):8} {pct:8.1f}%")
    print(f"{'ИТОГО':40} {total_exec:6} {total_hit:8} {100 * total_hit / total_exec:8.1f}%")
    return code


if __name__ == "__main__":
    sys.exit(main())
