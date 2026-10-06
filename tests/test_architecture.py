# keeps the domain layer (app/) independent of the web layer: app/ is plain python and must not
# depend on pydantic, fastapi, or anything in api/. the API layer converts into domain objects instead.
import ast
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent / "app"
FORBIDDEN_PACKAGES = {"pydantic", "fastapi", "starlette", "api"}


def _imported_packages(path: Path) -> set[str]:
    packages = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            packages |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            packages.add(node.module.split(".")[0])
    return packages


@pytest.mark.parametrize("path", sorted(APP_DIR.glob("*.py")), ids=lambda p: p.name)
def test_app_module_does_not_import_web_layer(path):
    assert not (_imported_packages(path) & FORBIDDEN_PACKAGES)
