"""Fórmula física de captación (objetivo del modelo, simulación y datos de demostración)."""

import pandas as pd
import pytest

from app.business.ml.physical_volume import NASA_POWER_CSV, estimated_liters_per_hour, fog_fraction, station_hours


def test_without_fog_there_is_no_capture_and_the_formula_matches_the_reference():
    one = pd.Series([100.0])
    assert estimated_liters_per_hour(pd.Series([94.0]), one, pd.Series([5.0]), 40)[0] == 0
    # η · LWC · U · A · 3,6 = 0,2 · 0,2 · 5 · 1 · 3,6
    assert estimated_liters_per_hour(one, one, pd.Series([5.0]), 1)[0] == pytest.approx(0.72)
    assert fog_fraction(pd.Series([97.5]), pd.Series([50.0]))[0] == pytest.approx(0.25)


@pytest.mark.skipif(not NASA_POWER_CSV.is_file(), reason="sin el clima de NASA POWER")
def test_station_hours_from_nasa_use_sensor_units_and_scale_with_the_mesh():
    climate = pd.read_csv(NASA_POWER_CSV, parse_dates=["measured_at"], nrows=48).set_index("measured_at")
    small, large = station_hours(climate, 20), station_hours(climate, 40)
    assert (small["presion_atmosferica"] > 600).all()  # hPa, no kPa
    assert small["niebla"].between(0, 100).all()
    assert large["volumen_captado"].sum() == pytest.approx(2 * small["volumen_captado"].sum())
