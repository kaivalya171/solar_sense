import pytest

from app.config import get_settings
from app.core.data.profile_store import MemoryProfileStore
from app.core.data.sites import SiteRegistry
from app.core.loadprofile.builder import ProfileInconsistent, build_load


@pytest.fixture(scope="module")
def registry():
    return SiteRegistry(get_settings().data_dir, MemoryProfileStore())


@pytest.mark.parametrize("site", ["jaipur_home", "ajmer_school"])
def test_demo_profiles_match_billed_units(registry, site):
    p = registry.get_profile(site)
    load = build_load(p, registry.get_year(site).frame.index)
    monthly = load.total_kwh.groupby(load.total_kwh.index.month).sum()
    for m in range(1, 13):
        assert abs(monthly[m] - p.monthly_units[m - 1]) <= 0.01 * p.monthly_units[m - 1]
    assert (load.base_kwh >= 0).all()


def test_jobs_exceeding_units_name_the_month(registry):
    p = registry.get_profile("ajmer_school")
    units = list(p.monthly_units)
    units[1] = 100  # February cannot hold a month of daily jobs
    with pytest.raises(ProfileInconsistent) as exc:
        build_load(p.model_copy(update={"monthly_units": units}), registry.get_year("ajmer_school").frame.index)
    assert exc.value.month == 2
