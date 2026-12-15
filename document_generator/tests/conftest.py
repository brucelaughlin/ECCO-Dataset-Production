import numpy as np
import pytest
import xarray as xr

from document_generator.utils import config


@pytest.fixture
def settings(tmp_path):
    """Settings using the real static config, without touching any granules."""
    s = config.load_settings(version='V4r6', granules_dir=tmp_path, discover=False)
    return s


def write_granule(path, product='OCEAN_TEMPERATURE_SALINITY', grid='native', n_extra=0):
    ds = xr.Dataset(
        {'THETA': (('time', 'j', 'i'), np.zeros((1, 2, 2), 'f4'),
                   {'long_name': 'Potential temperature', 'units': 'degree_C',
                    'standard_name': 'sea_water_potential_temperature', 'coverage_content_type': 'modelResult'})},
        attrs={'summary': 'This dataset provides things. More text.', 'title': f'ECCO {product} - V4r6'},
    )
    for n in range(n_extra):
        ds[f'V{n}'] = ds['THETA']
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(path)
    return path
