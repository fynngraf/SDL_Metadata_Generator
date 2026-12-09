"""
Review step 7, part 2b: the single steps of a run, tested on their own
(possible since main() was split into functions).
"""
from pathlib import Path

from readme_description_lookup import extract_descriptions
from sdl_metadata_generator import CoveragePlan, build_simulations, collect_items, prepare_coverage


def test_collect_items(tmp_path):
    exp = tmp_path / "exp"
    for path in ["J1/output/a.h5", "J1/b.par", "J10/c.par", "README.md", ".git/config", "J1/.DS_Store"]:
        (exp / path).parent.mkdir(parents=True, exist_ok=True)
        (exp / path).touch()
    (exp / "EmptyRun").mkdir()
    output_file = exp / "exp_metadata.json"
    output_file.touch()

    folders, files = collect_items(exp, output_file)

    # only top-level folders, no hidden ones
    assert folders == [Path("EmptyRun"), Path("J1"), Path("J10")]
    # all files, relative and sorted, without hidden files and the output file
    assert files == [Path("J1/b.par"), Path("J1/output/a.h5"), Path("J10/c.par"), Path("README.md")]


def test_build_simulations_takes_dataset_paths_from_datasets():
    datasets = [{"path": p} for p in ["J1/b.par", "J1/output/a.h5", "J10/c.par", "README.md"]]
    descriptions = extract_descriptions({"simulations": {"J1": "first run"}})

    simulations = build_simulations([Path("J1"), Path("J10"), Path("EmptyRun")], datasets, descriptions)

    by_name = {s["name"]: s for s in simulations}
    # "J1/" must not pick up the datasets of "J10"
    assert by_name["J1"]["datasetPaths"] == ["J1/b.par", "J1/output/a.h5"]
    assert by_name["J10"]["datasetPaths"] == ["J10/c.par"]
    assert by_name["EmptyRun"]["datasetPaths"] == []
    assert by_name["J1"]["description"] == "first run"
    assert by_name["J1"]["path"] == "J1/"


def test_no_coverage_section_gives_empty_plan():
    plan = prepare_coverage(None)
    plan.resolve_target(["a.txt"])
    assert plan.coverage_for("a.txt") is None


def test_shared_coverage_goes_to_target_only():
    plan = prepare_coverage({"temporal": {"start": "2004-12-26", "end": "2004-12-26"}, "target": "b.txt"})
    plan.resolve_target(["a.txt", "run1/b.txt"])
    assert plan.coverage_for("a.txt") is None
    assert plan.coverage_for("run1/b.txt") == {"temporalCoverage": {"startDate": "2004-12-26", "endDate": "2004-12-26"}}


def test_per_dataset_coverage_remembers_applied_paths():
    plan = prepare_coverage({"a.txt": {"temporal": {"start": "2004-12-26", "end": "2004-12-26"}},
                             "missing.txt": {"temporal": {"start": "2004-12-26", "end": "2004-12-26"}}})
    assert isinstance(plan, CoveragePlan)
    assert plan.coverage_for("a.txt") is not None
    assert plan.coverage_for("b.txt") is None
    assert plan.applied_paths == {"a.txt"}
