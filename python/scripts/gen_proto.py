"""
Генерация Python-кода из .proto файлов.

Использование (из python/):
    ..\.venv\Scripts\python.exe scripts\gen_proto.py

Импорт после `pip install -e python/gen`:
    from documind.search.v1 import search_pb2, search_pb2_grpc
"""
import subprocess
import sys
from pathlib import Path

# python/scripts/gen_proto.py → parents[2] = python/
REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = REPO_ROOT / "go" / "proto"
OUT_DIR = REPO_ROOT / "python" / "gen"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    proto_files = sorted(PROTO_DIR.rglob("*.proto"))
    if not proto_files:
        print(f"No .proto files found in {PROTO_DIR}", file=sys.stderr)
        return 1

    cmd = [
        sys.executable, "-m", "grpc_tools.protoc",
        f"-I{PROTO_DIR}",
        f"--python_out={OUT_DIR}",
        f"--grpc_python_out={OUT_DIR}",
        f"--pyi_out={OUT_DIR}",
        *[str(p) for p in proto_files],
    ]

    print("Running:", " ".join(str(c) for c in cmd))
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        return result.returncode

    _create_init_files(OUT_DIR)

    print(f"Generated Python code in {OUT_DIR}")
    print("Remember: pip install -e python/gen (editable install for imports)")
    return 0


def _create_init_files(source_root: Path) -> None:
    """
    Создаёт __init__.py во всех подпапках source_root/documind/**.
    """
    for path in source_root.rglob("*"):
        if path.is_dir() and path != source_root:
            init = path / "__init__.py"
            if not init.exists():
                init.touch()


if __name__ == "__main__":
    sys.exit(main())