"""
Description patterns in the README (readme_description_lookup.py):
"simulations:" and "datasets:", the most precise pattern wins.
"""
import re

import pytest

from readme_description_lookup import (
    extract_descriptions,
    extract_file_types,
    get_dataset_description,
    get_file_type,
    get_simulation_description,
    load_readme_yaml,
)


def describe(datasets, file_name, parent_folder=None, simulation="run1", parent=None):
    descriptions = extract_descriptions({"datasets": datasets})
    return get_dataset_description(descriptions, file_name, parent_folder, simulation, parent or parent_folder or "exp")


def test_most_precise_pattern_wins_regardless_of_order():
    datasets = {".h5": "any h5", "*-surface_cell.h5": "surface cell", "*_cell.h5": "cell"}
    assert describe(datasets, "run-surface_cell.h5", "output") == "surface cell"
    assert describe(datasets, "run_cell.h5", "output") == "cell"
    assert describe(datasets, "run_vertex.h5", "output") == "any h5"


def test_tie_first_listed_wins():
    datasets = {"a*.csv": "first", "*b.csv": "second"}
    assert describe(datasets, "ab.csv", "o") == "first"


def test_case_is_ignored():
    datasets = {".H5": "h5", "*-Fault.xdmf": "fault"}
    assert describe(datasets, "x-FAULT.XDMF", "o") == "fault"
    assert describe(datasets, "a.h5", "o") == "h5"


def test_extension_shorthand_and_multi_part_extension():
    datasets = {".gz": "gz", ".tar.gz": "tarball"}
    assert describe(datasets, "data.tar.gz", "o") == "tarball"
    assert describe(datasets, "data.gz", "o") == "gz"


def test_exact_file_name():
    assert describe({"README.md": "overview", ".md": "markdown"}, "README.md") == "overview"


def test_brackets_are_literal():
    datasets = {"run[1].csv": "literal"}
    assert describe(datasets, "run[1].csv", "o") == "literal"
    assert describe(datasets, "run1.csv", "o") == "Description of run1.csv"


def test_folder_pattern_wins_over_extension_only_in_its_folder():
    datasets = {".csv": "csv", "output/*.csv": "result", "input/*.csv": "input"}
    assert describe(datasets, "a.csv", "output") == "result"
    assert describe(datasets, "a.csv", "input") == "input"
    assert describe(datasets, "a.csv", "other") == "csv"


def test_folder_pattern_never_matches_files_in_experiment_folder():
    assert describe({"exp/*": "folder"}, "README.md", None) == "Description of README.md"


def test_folder_pattern_with_wildcard():
    assert describe({"output_*/*": "output"}, "a.h5", "output_scen4_normal") == "output"


def test_precision_counts_folder_and_file_name():
    datasets = {
        "seissol_param/*": "input files",
        ".par": "parameter file",
        "output/*": "output",
        "*-surface_cell.h5": "surface cell",
    }
    assert describe(datasets, "main.par", "seissol_param") == "input files"
    assert describe(datasets, "x-surface_cell.h5", "output") == "surface cell"
    assert describe(datasets, "energy.csv", "output") == "output"


def test_no_match_gives_generic_description():
    assert describe({".h5": "h5"}, "a.csv", "o") == "Description of a.csv"


def test_placeholders():
    datasets = {".h5": "{simulation} / {parent}: output"}
    assert describe(datasets, "a.h5", "output", simulation="run1", parent="output") == "run1 / output: output"
    # other text in {} stays as it is
    assert describe({".h5": "{simulation}: {{ mu_s }} {x}"}, "a.h5", "o") == "run1: {{ mu_s }} {x}"


def test_simulation_patterns_and_placeholders():
    descriptions = extract_descriptions(
        {"simulations": {"Phi03_*": "{simulation}: Phi03", "Phi03_scen4_*": "scenario 4"}}
    )
    assert get_simulation_description(descriptions, "Phi03_scen4_1") == "scenario 4"
    assert get_simulation_description(descriptions, "phi03_scen6_2") == "phi03_scen6_2: Phi03"
    assert get_simulation_description(descriptions, "Phi07_scen4_3") == "Description of Phi07_scen4_3"


@pytest.mark.parametrize("data, message", [
    ({"extensions": {".h5": "x"}}, '"extensions:"'),
    ({"folders": {"run1": "x"}}, '"folders:"'),
    ({"folders_fallback": {"Mesh": "x"}}, '"folders_fallback:"'),
    ({"filename_keywords": {"surface": "x"}}, '"filename_keywords:"'),
    ({"datasets": {".h5": {"description": "x", "priority": True}}}, '"priority" no longer exists'),
    ({"datasets": {".h5": "{folder}: x"}}, '"{folder}"'),
    ({"datasets": {"a/b/*.h5": "x"}}, 'more than one "/"'),
    ({"simulations": {"a/b": "x"}}, 'must not contain "/"'),
    ({"datasets": ["*.h5"]}, '"datasets:" must contain'),
])
def test_invalid_description_sections_stop_with_a_hint(data, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        extract_descriptions(data)


def test_unquoted_star_pattern_gives_one_line_hint(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text('# Exp\n\n```yaml\nname: "x"\ndatasets:\n  *-fault.xdmf: "fault"\n```\n', encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_readme_yaml(str(readme))
    message = str(error.value)
    assert "line 6" in message
    assert "must be quoted" in message
    assert "\n" not in message


# --- file types ("file_types:" section) -------------------------------------

def file_type(file_types, file_name, parent_folder=None):
    return get_file_type(extract_file_types({"file_types": file_types}), file_name, parent_folder)


def test_file_type_folder_rule_and_more_precise_pattern():
    file_types = {".csv": "product", "input/*": "input", "input/*.csv": "product", "*": "output"}
    assert file_type(file_types, "parameters.par", "input") == "input"
    assert file_type(file_types, "stations.csv", "input") == "product"
    assert file_type(file_types, "energy.csv", "output") == "product"
    assert file_type(file_types, "fault.h5", "output") == "output"


def test_file_type_folder_rule_only_for_the_folder_directly_above():
    # like "datasets:": "input/*" does not reach into input/stations/
    assert file_type({"input/*": "input"}, "a.csv", "stations") is None


def test_file_type_without_match_is_none():
    assert file_type({".h5": "output"}, "a.zip", "o") is None


def test_all_four_sdl_file_types_are_accepted():
    for value in ["input", "output", "product", "input_parameter"]:
        assert file_type({"*": value}, "a.x") == value


@pytest.mark.parametrize("value", ["data_product", "Output", "Data product", "", ["output"]])
def test_invalid_file_type_stops_with_the_allowed_values(value):
    with pytest.raises(ValueError, match="use one of: input, output, product, input_parameter"):
        extract_file_types({"file_types": {".h5": value}})


def test_missing_file_types_section_stops_with_a_hint():
    with pytest.raises(ValueError, match='no "file_types:" section'):
        extract_file_types({"datasets": {".h5": "x"}})
