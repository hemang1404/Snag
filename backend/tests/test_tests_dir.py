"""Finding where a repository keeps its tests, from configurations seen in real projects."""

from snag.core.astutil import tests_dir as find_tests_dir


def _repo(tmp_path, files: dict[str, str]):
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    return tmp_path


def test_package_listed_before_a_test_file(tmp_path):
    """inflection: testpaths = ["inflection", "test_inflection.py"] (the package is there for doctests)."""
    root = _repo(tmp_path, {
        "pyproject.toml": '[tool.pytest.ini_options]\ntestpaths = ["inflection", "test_inflection.py"]\n',
        "inflection/__init__.py": "", "test_inflection.py": ""})
    assert find_tests_dir(root) == "."


def test_package_listed_before_a_tests_folder(tmp_path):
    root = _repo(tmp_path, {
        "pytest.ini": "[pytest]\ntestpaths = mylib tests\n",
        "mylib/__init__.py": "", "tests/test_x.py": ""})
    assert find_tests_dir(root) == "tests"


def test_plain_layouts_are_unchanged(tmp_path):
    assert find_tests_dir(_repo(tmp_path / "a", {"pytest.ini": "[pytest]\ntestpaths = spec\n", "spec/check_x.py": ""})) == "spec"
    assert find_tests_dir(_repo(tmp_path / "b", {"tests/test_x.py": ""})) == "tests"
    assert find_tests_dir(_repo(tmp_path / "c", {"test_x.py": ""})) == "."
