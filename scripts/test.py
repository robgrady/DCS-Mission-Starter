#!/usr/bin/env python3
"""Fast development checks by default; --full keeps the entire release suite.

Use --targeted with one or more feature areas, or --list-targets to explore.
pytest-xdist is optional. Keep shared mission fixtures on one worker.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
QUICK_TESTS = (
    'test_recipe_contract.py', 'test_quick_flight_contract.py',
    'test_mission_kit_wiring.py', 'test_architecture_contracts.py',
    'test_generation_capacity.py', 'test_pack_publication.py',
    'test_parking_directions.py', 'test_parking_headings.py',
    'test_player_parking.py', 'test_test_runner.py',
    # Rebuild all three shared missions, plus one in two fresh interpreters.
    # The engine and release suites exercise every interpreter/seed case.
    'test_determinism.py::test_a_share_link_rebuilds_the_same_mission',
    'test_determinism.py::test_the_mission_survives_a_different_python_hash_seed[carrier]',
)


# Short test-file stems keep the area list easy to audit. An overlap is useful
# where the same regression crosses workflows. The full run discovers tests
# independently, including new modules that have yet to be classified.
TARGETS = {
    'accounts': 'accounts account_browser mission_sharing contact credits',
    'aircraft': 'f104g pending_aircraft loadout_shape loadouts player_loadout static_liveries pydcs_patches',
    'builder': 'squadron_operations squadron_flights squadron_timing squadron_editor builder_ux recipe_contract architecture_contracts readiness exact_authoring precision_recipe veteran_wingmen separate_client_groups',
    'carrier': 'boat_card case3 iraq_carrier intruder_deck',
    'comms': 'commplan comms_truth fieldguide saydo',
    'docs': 'admin_docs user_guide_browser docs_fresh sources release_identity theater_chart',
    'engine': 'determinism generation_capacity phase_contracts placement_baselines red_air_placement regressions pydcs_patches',
    'fly-now': 'fly_now_browser quick_flight_contract bfm_ladder readiness',
    'history': 'historical_content historical_coverage historical_deployments historical_library historical_library_ux authentic gwot_era',
    'library': 'library_contracts library_discovery library_editable_packs library_promises library_shelf catalog_performance catalog_truth exercise_edits',
    'maps': 'workspace chart_workspace route_chart field_chart visual_airfields mission_layers terrain_bases every_map_builds map_bounds afghanistan_export air_corridors corridors_germany corridors_syria nttr iraq_carrier',
    'mcp': 'mcp mcp_analytics mcp_diagnostics mcp_discovery mcp_path mission_kit_wiring',
    'packs': 'pack_delivery pack_format pack_prompt pack_publication pack_replication pack_storage_errors exercise_edits',
    'parking': 'field_chart visual_airfields mission_layers parking_directions parking_headings player_parking alignment_ramps ramp_heavies static_liveries lineup',
    'refueling': 'aar aar_academy aar_hud aar_wizard',
    'release': 'packaging preflight_parallel test_runner release_identity docs_fresh',
    'routes': 'squadron_timing route_chart workspace chart_workspace routing authored_route authored_route_browser precision_recipe timing map_bounds',
    'templates': 'templates library_promises terrain_bases',
    'squadron': 'dks_inspector dks_campaign dks_import dks_operations dks_inspector_ui dks_readiness_ui dks_review dks_pages dks_ui group_playback squadron_operations squadron_flights squadron_timing squadron_editor readiness workspace',
    'training': 'bcourse checkride courses first_flight formation pattern squadron_cap',
    'ui': 'dks_inspector_ui dks_readiness_ui dks_ui group_playback squadron_editor station_editor chart_workspace field_chart route_chart a11y branding_and_beta builder_ux flightline ga refactor_browser startup_browser time_to_first_action',
    'white-knights': 'wk wk_coach proud_phantom_lineup repair_phantom',
}


def target_files(areas):
    return list(dict.fromkeys(f'test_{stem}.py' for area in areas
                              for stem in TARGETS[area].split()))


def worker_count(full, requested=None, cpus=None, targets=()):
    cpus = cpus or os.cpu_count() or 1
    if requested in (None, 'auto'):
        if targets:
            return min(cpus, 4, len(target_files(targets)))
        if not full:
            return 1 if requested is None else min(4, cpus)
        # Use up to four on small hosts, scaling to seven on larger ones.
        return min(cpus, max(4, min(7, cpus // 2)))
    try:
        count = int(requested)
    except (TypeError, ValueError) as e:
        raise ValueError('workers must be auto or a positive integer') from e
    if count < 1:
        raise ValueError('workers must be auto or a positive integer')
    return count


def pytest_args(full=False, workers=None, has_xdist=False, cpus=None, profile=False, targets=()):
    if full and targets:
        raise ValueError('choose either --full or --targeted')
    files = target_files(targets) if targets else QUICK_TESTS
    count = worker_count(full, workers, cpus, targets)
    args = ['tests'] if full else [f'tests/{name}' for name in files]
    args += ['-q']
    if count > 1 and has_xdist:
        # The standalone template matrix has independent builds and no shared
        # module fixtures. Split it across workers to avoid one long tail.
        distribution = 'load' if set(targets) == {'templates'} else 'loadfile'
        args += ['-n', str(count), '--dist', distribution]
    if profile:
        args += ['--durations=20']
    return args


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--quick', action='store_true', help='development checks (default)')
    mode.add_argument('--targeted', nargs='+', choices=sorted(TARGETS), metavar='AREA',
                      help='run one or more areas, e.g. --targeted maps parking')
    mode.add_argument('--full', action='store_true', help='discover the entire suite')
    mode.add_argument('--list-targets', action='store_true', help='show areas and test files')
    parser.add_argument('--workers', default=os.environ.get('TEST_WORKERS'))
    parser.add_argument('--profile', action='store_true')
    options, extra = parser.parse_known_args(argv)
    if options.list_targets:
        for area in sorted(TARGETS):
            print(f'{area:<16} {TARGETS[area]}')
        return 0
    areas = options.targeted or []
    has_xdist = importlib.util.find_spec('xdist') is not None
    try:
        count = worker_count(options.full, options.workers, targets=areas)
        args = pytest_args(options.full, count, has_xdist, profile=options.profile, targets=areas)
    except ValueError as e:
        parser.error(str(e))
    mode = 'Full release suite' if options.full else 'Quick development checks'
    if areas:
        mode = 'Targeted checks (' + ', '.join(areas) + ')'
    actual_workers = count if has_xdist else 1
    print(f'{mode} · {actual_workers} worker(s)', flush=True)
    if not has_xdist and count > 1:
        print('pytest-xdist unavailable; running serially. Install it to enable parallel tests.', flush=True)
    with tempfile.TemporaryDirectory(prefix='sortie-tests-') as temporary:
        env = dict(os.environ)
        for name in ('PACKS', 'SPONSOR', 'ANALYTICS', 'CONTACT', 'CREDITS', 'ACCOUNTS'):
            env[f'{name}_DATA_DIR'] = str(Path(temporary) / name.lower())
        result = subprocess.call([sys.executable, '-m', 'pytest', *args, *extra], cwd=ROOT, env=env)
    return result


if __name__ == '__main__':
    raise SystemExit(main())
