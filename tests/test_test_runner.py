"""Fast checks are explicit; release runs retain every test and shared fixtures."""
from pathlib import Path

import pytest

from scripts import test as runner


def test_full_mode_runs_every_test_without_filters():
    args = runner.pytest_args(full=True, has_xdist=True, cpus=14)
    assert args == ['tests', '-q', '-n', '7', '--dist', 'loadfile']


def test_quick_mode_covers_user_contracts_and_real_archive_generation():
    args = runner.pytest_args()
    assert 'tests/test_recipe_contract.py' in args
    assert 'tests/test_parking_directions.py' in args
    assert 'tests/test_determinism.py::test_a_share_link_rebuilds_the_same_mission' in args
    assert any('different_python_hash_seed[carrier]' in arg for arg in args)
    assert runner.pytest_args(targets=['engine'])[0] == 'tests/test_determinism.py'
    assert '-n' not in args
    for arg in args:
        if arg.startswith('tests/'):
            assert (runner.ROOT / arg.split('::')[0]).is_file()


def test_optional_parallelism_and_worker_override():
    assert runner.pytest_args(full=True, has_xdist=False, cpus=14) == ['tests', '-q']
    assert runner.worker_count(True, cpus=8) == 4
    assert runner.worker_count(True, cpus=2) == 2
    assert runner.worker_count(True, cpus=1) == 1
    assert runner.worker_count(False, 'auto', cpus=14) == 4
    assert '-n' not in runner.pytest_args(full=True, workers='1', has_xdist=True)
    assert runner.pytest_args(full=True, workers='6', has_xdist=True)[3] == '6'


@pytest.mark.parametrize('value', ['0', '-1', 'lots'])
def test_invalid_worker_count_is_clear(value):
    with pytest.raises(ValueError, match='positive integer'):
        runner.worker_count(True, value)


def test_profiling_is_available_without_changing_selection():
    args = runner.pytest_args(full=True, profile=True)
    assert args == ['tests', '-q', '--durations=20']


def test_all_test_modules_are_reachable_by_area():
    files = {p.name for p in (runner.ROOT / 'tests').glob('test_*.py')}
    assert set(runner.target_files(runner.TARGETS)) == files


def test_target_selection_preserves_order_without_repeating_overlaps():
    areas = ['maps', 'templates', 'maps']
    args = runner.pytest_args(targets=areas, cpus=14, has_xdist=True)
    assert args.count('tests/test_terrain_bases.py') == 1
    assert 'tests/test_templates.py' in args
    assert 'tests/test_every_map_builds.py' in args
    assert 'tests/test_accounts.py' not in args
    assert args[-4:] == ['-n', '4', '--dist', 'loadfile']
    assert runner.worker_count(False, cpus=14, targets=['carrier']) == 4


def test_template_matrix_can_spread_independent_builds_across_workers():
    args = runner.pytest_args(targets=['templates'], has_xdist=True, cpus=8)
    assert args[-4:] == ['-n', '3', '--dist', 'load']


def test_list_areas_needs_no_pytest_process(capsys, monkeypatch):
    monkeypatch.setattr(runner.subprocess, 'call', lambda *a, **kw: pytest.fail('ran pytest'))
    assert runner.main(['--list-targets']) == 0
    assert set(runner.TARGETS) == {line.split()[0] for line in capsys.readouterr().out.splitlines()}


@pytest.mark.parametrize('args', [
    ['--targeted', 'unknown'], ['--targeted'], ['--quick', '--full'],
    ['--targeted', 'maps', '--full'], ['--workers', '0'],
])
def test_invalid_selection_does_not_silently_run_a_different_suite(args):
    with pytest.raises(SystemExit) as error:
        runner.main(args)
    assert error.value.code == 2


def test_cli_passes_through_filters_exit_status_and_isolates_data(monkeypatch):
    stores = []
    def capture(cmd, cwd, env):
        assert cwd == runner.ROOT
        assert cmd[1:3] == ['-m', 'pytest']
        assert cmd[3:] == ['tests/test_boat_card.py', 'tests/test_case3.py',
                           'tests/test_iraq_carrier.py', 'tests/test_intruder_deck.py', '-q', '--durations=20', '-k', 'smoke']
        for store in ('ACCOUNTS', 'PACKS', 'CREDITS', 'SPONSOR', 'CONTACT', 'ANALYTICS'):
            stores.append(Path(env[f'{store}_DATA_DIR']))
        assert len(set(stores)) == 6
        assert all(p.parent.is_dir() and p.parent != runner.ROOT for p in stores)
        return 5

    monkeypatch.setattr(runner.subprocess, 'call', capture)
    monkeypatch.setattr(runner.importlib.util, 'find_spec', lambda name: None)
    monkeypatch.setenv('TEST_WORKERS', '6')
    assert runner.main(['--targeted', 'carrier', '--profile', '-k', 'smoke']) == 5
    assert stores and all(not p.parent.exists() for p in stores)
