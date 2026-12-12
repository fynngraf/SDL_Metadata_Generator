"""
End-to-end tests: the generator is run as a command, like a user (or a
SLURM job) would run it. Review steps 1, 2, 4 and 5.
"""
import json
import shutil

from conftest import REPO_ROOT, replace_readme_coverage, replace_readme_line, run_generator


def read_output(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_runs_from_another_directory_without_terminal(experiment, tmp_path):
    # B1, B4: started elsewhere, stdin empty, output next to the given --output_dir
    out_dir = tmp_path / "out"
    result = run_generator("--path", experiment, "--output_dir", out_dir, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert (out_dir / "exp_metadata.json").exists()
    assert not (tmp_path / "templates").exists()


def test_path_is_required():
    result = run_generator()
    assert result.returncode != 0
    assert "--path" in result.stderr


def test_dot_as_path_gives_real_experiment_name(experiment, tmp_path):
    # B5
    result = run_generator("--path", ".", "--output_dir", tmp_path / "out", cwd=experiment)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out" / "exp_metadata.json").exists()


def test_existing_output_needs_force(experiment, tmp_path):
    out_dir = tmp_path / "out"
    assert run_generator("--path", experiment, "--output_dir", out_dir).returncode == 0
    second = run_generator("--path", experiment, "--output_dir", out_dir)
    assert second.returncode != 0
    assert "use --force" in second.stderr
    assert run_generator("--path", experiment, "--output_dir", out_dir, "--force").returncode == 0


def test_special_characters_give_valid_json(experiment, tmp_path):
    # A1, A2, A3: quotes, backslash, Jinja-like text, odd README keys
    readme = experiment / "README.md"
    replace_readme_line(readme, "keywords:",
                        'keywords: ["seissol"]\nnote: \'The "Sumatra" run, see C:\\data, uses {{ mu_s }} and {% raw %}\''
                        '\nall_datasets: "x"\n2026: "year"')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    data = read_output(tmp_path / "out" / "exp_metadata.json")
    assert data["note"] == 'The "Sumatra" run, see C:\\data, uses {{ mu_s }} and {% raw %}'
    assert data["2026"] == "year"


def test_generated_keys_in_readme_stop_the_run(experiment, tmp_path):
    replace_readme_line(experiment / "README.md", "keywords:", 'keywords: ["seissol"]\nauthors: "x"')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode != 0
    assert "authors" in result.stderr


def test_unquoted_author_ids_and_version(experiment, tmp_path):
    # A4, A5
    readme = experiment / "README.md"
    replace_readme_line(readme, "author:", "author: [68, 81, 36, 82, 36]")
    replace_readme_line(readme, "version:", "version: 2")
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    assert "listed more than once" in result.stderr
    data = read_output(tmp_path / "out" / "exp_metadata.json")
    assert [a["familyName"] for a in data["authors"]] == ["Madden", "Ulrich", "Christadler", "Gabriel"]
    assert data["versions"][0]["version"] == "2"


def test_unknown_author_id_stops_the_run(experiment, tmp_path):
    replace_readme_line(experiment / "README.md", "author:", 'author: ["36", "99"]')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode != 0
    assert "not found in authors.json: 99" in result.stderr


def test_decimal_version_stops_the_run(experiment, tmp_path):
    replace_readme_line(experiment / "README.md", "version:", "version: 1.10")
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode != 0
    assert "in quotes" in result.stderr


def test_hidden_files_and_unknown_extensions(experiment, tmp_path):
    # B2, B6, B7: no questions, hidden files skipped, one summary warning
    (experiment / ".git" / "hooks").mkdir(parents=True)
    for name in [".git/config", ".DS_Store", "desktop.ini", "Makefile", "a.zip", "b.zip"]:
        (experiment / name).touch()
    replace_readme_line(experiment / "README.md", "file_types:", 'file_types:\n  "Makefile": "output"\n  ".zip": "output"')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    assert "Skipped hidden/system files and folders: .DS_Store, .git, desktop.ini" in result.stderr
    assert "(no extension) (1 file), .zip (2 files)" in result.stderr
    data = read_output(tmp_path / "out" / "exp_metadata.json")
    paths = {d["path"]: d for d in data["versions"][0]["datasets"]}
    assert not any(p.startswith(".") or p == "desktop.ini" for p in paths)
    assert paths["Makefile"]["fileFormat"] == "UNKNOWN"
    assert paths["a.zip"]["fileFormat"] == "ZIP"
    assert [s["name"] for s in data["versions"][0]["simulations"]] == [
        "Phi03_scen4_32829263", "Phi03_scen6_32911609", "Phi07_Scen4_32606199", "Phi07_Scen6_32765192"
    ]


def test_coverage_target_by_path(experiment, tmp_path):
    # A11
    replace_readme_coverage(
        experiment / "README.md",
        "coverage:\n"
        "  temporal: {start: 2011-03-11T23:46:00-05:00, end: 2011-03-11T23:46:00-05:00}\n"
        "  target: Phi03_scen4_32829263/parameters_scen4_Phi03_normal.par",
    )
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    datasets = read_output(tmp_path / "out" / "exp_metadata.json")["versions"][0]["datasets"]
    with_coverage = [d for d in datasets if "temporalCoverage" in d]
    assert [d["path"] for d in with_coverage] == ["Phi03_scen4_32829263/parameters_scen4_Phi03_normal.par"]
    # A12: converted to UTC
    assert with_coverage[0]["temporalCoverage"] == {"startDate": "2011-03-12", "endDate": "2011-03-12"}


def test_tables_are_not_changed_by_a_run(experiment, tmp_path):
    # B3
    tables = sorted((REPO_ROOT / "templates").glob("*.json"))
    before = {t.name: t.read_bytes() for t in tables}
    (experiment / "new.weird").touch()
    replace_readme_line(experiment / "README.md", "file_types:", 'file_types:\n  ".weird": "output"')
    assert run_generator("--path", experiment, "--output_dir", tmp_path / "out").returncode == 0
    assert {t.name: t.read_bytes() for t in tables} == before


def test_user_error_is_one_line_without_traceback(experiment, tmp_path):
    # review D: errors caused by the input are shown as "ERROR: ..." with exit code 1
    replace_readme_line(experiment / "README.md", "author:", 'author: ["99"]')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 1
    assert "ERROR: Author ID(s) not found in authors.json: 99" in result.stderr
    assert "Traceback" not in result.stderr


def test_debug_shows_traceback_for_user_error(experiment, tmp_path):
    replace_readme_line(experiment / "README.md", "author:", 'author: ["99"]')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out", "--debug")
    assert result.returncode != 0
    assert "Traceback" in result.stderr


def test_missing_authors_table_stops_the_run(experiment, tmp_path):
    templates = tmp_path / "templates"
    shutil.copytree(REPO_ROOT / "templates", templates)
    (templates / "authors.json").unlink()
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out", "--templates_dir", templates)
    assert result.returncode == 1
    assert "ERROR: Authors table not found" in result.stderr


def test_files_in_experiment_folder_ignore_folder_patterns(experiment, tmp_path):
    # C8: a "<folder>/*" pattern named like the experiment folder must not apply
    # to files directly in the experiment folder (they have no parent folder)
    replace_readme_line(experiment / "README.md", "datasets:", 'datasets:\n  "exp/*": "must not be used"')
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    datasets = read_output(tmp_path / "out" / "exp_metadata.json")["versions"][0]["datasets"]
    readme = next(d for d in datasets if d["path"] == "README.md")
    assert readme["description"] == "Description of README.md"


def test_simulation_placeholder_for_files_in_experiment_folder(experiment, tmp_path):
    # "{simulation}" is the top-level folder; files directly in the experiment
    # folder get the experiment folder's name instead of a literal "{simulation}"
    (experiment / "submit.sh").touch()
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 0, result.stderr
    datasets = {d["path"]: d for d in read_output(tmp_path / "out" / "exp_metadata.json")["versions"][0]["datasets"]}
    assert datasets["submit.sh"]["description"] == "exp: Slurm batch scheduling script"
    run_scripts = [d for p, d in datasets.items() if p.startswith("Phi03_scen4_32829263/") and p.endswith(".sh")]
    assert run_scripts and run_scripts[0]["description"] == "Phi03_scen4_32829263: Slurm batch scheduling script"


def test_old_readme_sections_stop_the_run(experiment, tmp_path):
    replace_readme_line(experiment / "README.md", "datasets:", "extensions:")
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 1
    assert 'ERROR: README uses description sections that no longer exist: "extensions:"' in result.stderr
    assert not (tmp_path / "out" / "exp_metadata.json").exists()


def test_files_without_file_type_stop_the_run_and_are_listed(experiment, tmp_path):
    for name in ["Makefile", "a.zip", "Phi03_scen4_32829263/notes.txt"]:
        (experiment / name).touch()
    result = run_generator("--path", experiment, "--output_dir", tmp_path / "out")
    assert result.returncode == 1
    assert 'ERROR: No file type for 3 dataset(s) - add patterns under "file_types:" in README.md:' in result.stderr
    for path in ["Makefile", "a.zip", "Phi03_scen4_32829263/notes.txt"]:
        assert path in result.stderr
    assert not (tmp_path / "out" / "exp_metadata.json").exists()
