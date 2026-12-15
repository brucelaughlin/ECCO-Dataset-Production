import numpy as np
import xarray as xr

from document_generator.utils import cdf_extract, utils_general


def make_var():
    return xr.DataArray(
        np.zeros((1, 2), 'f4'), dims=('time', 'i'), name='THETA',
        attrs={'units': 'degree_C', 'standard_name': 'sea_water_potential_temperature',
               'source': 'http://example.org/a:b', 'valid_max': np.float32(31.35), 'comment': 'skip me',
               'flag_values': np.array([0, 1], 'i1')})


def test_cdl_lines_keep_values_verbatim():
    lines = cdf_extract.cdl_lines(make_var())
    assert lines[0] == 'float32 THETA(time, i)'
    assert 'THETA:standard_name = "sea_water_potential_temperature"' in lines
    assert 'THETA:units = "degree_C"' in lines
    assert 'THETA:source = "http://example.org/a:b"' in lines
    assert 'THETA:valid_max = 31.35' in lines
    assert 'THETA:flag_values = 0, 1' in lines
    assert not any('comment' in l for l in lines)


def test_field_table_keeps_rows_aligned_when_long_name_missing(settings):
    ds = xr.Dataset({
        'A': ('x', [1.0], {'long_name': 'first', 'units': 'm'}),
        'B': ('x', [1.0], {}),
        'C': ('x', [1.0], {'long_name': 'third', 'units': 's'}),
    })
    rows = [l for l in cdf_extract.field_table(settings, ds, 'T', 'native', 'lab') if l.startswith(r'\seqsplit')]
    variable_rows = rows[-3:]
    assert variable_rows[0].startswith(r'\seqsplit{A} & first & m')
    assert variable_rows[1].startswith(r'\seqsplit{B} & N/A & --none--')
    assert variable_rows[2].startswith(r'\seqsplit{C} & third & s')


def test_field_table_label_is_given_label(settings):
    ds = xr.Dataset({'A': ('x', [1.0], {'long_name': 'a'})})
    lines = cdf_extract.field_table(settings, ds, 'T', 'native', 'tab:native:variable:T:fields')
    assert r'\label{tab:native:variable:T:fields} \\' in lines


def test_match_granule_is_exact(tmp_path):
    paths = [tmp_path / 'OCEAN_3D_MOMENTUM_TEND_X_DISS_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc',
             tmp_path / 'OCEAN_3D_MOMENTUM_TEND_X_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc']
    assert cdf_extract.match_granule('OCEAN_3D_MOMENTUM_TEND_X', paths) == paths[1]
    assert cdf_extract.match_granule('MISSING', paths) is None
    legacy = [tmp_path / 'GRID_GEOMETRY_ECCO_V4r6_native_llc0090.nc']
    assert cdf_extract.match_granule('GRID_GEOMETRY_ECCO', legacy) == legacy[0]


def test_filename_parsing():
    name = 'OCEAN_TEMPERATURE_SALINITY_mon_mean_1992-01_ECCO_V4r6_native_llc0090.nc'
    assert utils_general.product_short_name(name) == 'OCEAN_TEMPERATURE_SALINITY'
    assert utils_general.grid_type_from_name(name) == 'native'
    assert utils_general.grid_type_from_name('X_ECCO_V4r4_lat-lon_0p50deg.nc') == 'latlon'
    assert utils_general.grid_type_from_name('X_snap_ECCO_V4r4_1D.nc') == '1D'
    assert utils_general.grid_type_from_name('README.nc') is None
    assert utils_general.product_short_name('GRID_GEOMETRY_ECCO_V4r6_latlon_0p50deg.nc') == 'GRID_GEOMETRY'


def test_time_label(settings):
    assert utils_general.time_label('X_mon_mean_1992-01_ECCO_V4r6_native.nc', settings) == 'Monthly Mean'
    assert utils_general.time_label('X_day_mean_1992-01-01_ECCO_V4r6_native.nc', settings) == 'Daily Mean'
    assert utils_general.time_label('X_snap_ECCO_V4r4_1D.nc', settings) == 'Snapshot'
    assert utils_general.time_label('GRID_GEOMETRY_ECCO_V4r6_native.nc', settings) is None
