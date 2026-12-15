import numpy as np
import pytest

from document_generator.utils import cdf_plotter, config, utils_general, utils_json

from conftest import write_granule


def test_static_tab_char_is_a_real_tab(settings):
    assert settings.static['tab_char'] == '\t'


def test_parse_version():
    assert config.parse_version('..._ECCO_V4r6_native.nc') == (4, 6)
    assert config.parse_version('V5r12') == (5, 12)
    assert config.parse_version('nothing') is None


def test_version_and_grids_inferred_from_granules(tmp_path, monkeypatch):
    write_granule(tmp_path / 'any/where/OCEAN_TEMPERATURE_SALINITY_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc')
    write_granule(tmp_path / 'SEA_SURFACE_HEIGHT_mon_mean_1992-01_ECCO_V4r6_latlon_0p50deg.nc')
    monkeypatch.setattr(config, 'USER_CONFIG_FILE', tmp_path / 'absent.yaml')
    s = config.load_settings(granules_dir=tmp_path)
    assert s.version == 'V4r6'
    assert s.grid_types == ['native', 'latlon']
    assert s.example_granules['native'].name.startswith('OCEAN_TEMPERATURE_SALINITY')
    assert s.active_sections() == [('variable', 'native'), ('variable', 'latlon')]


def test_mixed_versions_require_explicit_version(tmp_path, monkeypatch):
    write_granule(tmp_path / 'A_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc')
    write_granule(tmp_path / 'B_mon_mean_1992-01_ECCO_V4r4_native_llc0090.nc')
    monkeypatch.setattr(config, 'USER_CONFIG_FILE', tmp_path / 'absent.yaml')
    with pytest.raises(config.ConfigError, match='Could not determine'):
        config.load_settings(granules_dir=tmp_path)


def test_empty_granules_dir_is_a_clear_error(tmp_path):
    with pytest.raises(config.ConfigError, match='No granules found'):
        config.load_settings(version='V4r6', granules_dir=tmp_path)


def test_unknown_example_granule_is_a_clear_error(tmp_path):
    write_granule(tmp_path / 'A_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc')
    with pytest.raises(config.ConfigError, match='example_granule_native'):
        config.load_settings(version='V4r6', granules_dir=tmp_path,
                             user_overrides={'example_granule_native': 'nope.nc'})


def test_introduction_text(settings):
    g = {'name': 'ocean temperature and salinity', 'frequency': 'AVG_DAY, AVG_MON, SNAP'}
    text = utils_json.introduction_text(g, 'native', settings)
    assert text.startswith('This dataset provides ocean temperature and salinity at daily-average, '
                           'monthly-average, and hourly snapshot time resolutions.')
    assert 'ECCO Version 4 Release 6 (V4r6)' in text
    invariant = utils_json.introduction_text({'name': 'x', 'frequency': 'TIME-INVARIANT'}, 'latlon', settings)
    assert '(time-invariant).' in invariant
    none = utils_json.introduction_text({'name': 'x'}, '1D', settings)
    assert 'without a specified time resolution' in none


@pytest.mark.parametrize('product,var,expected', [
    ('OCEAN_TEMPERATURE_SALINITY', 'THETA', 'thermal'),
    ('OCEAN_MIXED_LAYER_DEPTH', 'MXLDEPTH', 'deep'),
    ('OCEAN_DENS_STRAT_PRESS', 'RHOAnoma', 'dense'),
    ('OCEAN_VELOCITY', 'UVEL', 'balance'),
    ('SEA_ICE_CONC_THICKNESS', 'SIarea', 'ice'),
    ('SEA_ICE_CONC_THICKNESS', 'SIheff', 'jet'),
    ('SEA_SURFACE_HEIGHT', 'SSH', 'jet'),
])
def test_colormap_rules_match_product(settings, product, var, expected):
    cmap, cmin, cmax = cdf_plotter.color_settings(settings, product, var, np.array([-2.0, 1.0, np.nan]))
    assert cmap.name.removeprefix('cmo.') == expected


def test_symmetric_and_fixed_limits(settings):
    _, cmin, cmax = cdf_plotter.color_settings(settings, 'OCEAN_VELOCITY', 'UVEL', np.array([-2.0, 1.0]))
    assert (cmin, cmax) == pytest.approx((-1.6, 1.6))
    _, cmin, cmax = cdf_plotter.color_settings(settings, 'OCEAN_MIXED_LAYER_DEPTH', 'MXLDEPTH', np.array([5.0]))
    assert (cmin, cmax) == (0, 250)


def test_prepare_templates_only_inputs_sections_that_exist(tmp_path, monkeypatch):
    write_granule(tmp_path / 'granules/OCEAN_TEMPERATURE_SALINITY_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc')
    s = config.load_settings(version='V4r6', granules_dir=tmp_path / 'granules')
    # Redirect workspace outputs into tmp_path; templates are still read from the real project.
    monkeypatch.setitem(s.static, 'latex_modified_input_files', str(tmp_path / 'latex'))
    monkeypatch.setitem(s.static, 'json_modified_input_files', str(tmp_path / 'json'))
    utils_general.prepare_templates(s)
    main = (tmp_path / 'latex' / s.static['compendium_tex_file_name']).read_text()
    assert r'\input{native_variables_tables.tex}' in main
    assert 'coords_table' not in main and 'latlon_variables' not in main and '1D_variables' not in main
    assert 'V4r6' in main and 'V-NUM' not in main
