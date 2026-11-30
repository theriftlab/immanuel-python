"""
This file is part of immanuel - (C) The Rift Lab
Author: Robert Davies (robert@theriftlab.com)


Aspect calculations are compared against those found by astro.com.
Where possible, astro.com's aspects table is the preferred source
of data, but the chart visual is also used to confirm data not in
the table.

"""

import math

from pytest import fixture

from immanuel.const import calc, chart
from immanuel.reports import aspect
from immanuel.settings import Config
from immanuel.tools import convert, date, ephemeris


@fixture
def objects():
    config = Config()
    lat, lon = [convert.string_to_dec(v) for v in ("32n43", "117w09")]
    jd = date.to_jd("2000-01-01 10:00", lat, lon)
    return ephemeris.get_objects(
        config.objects, jd, lat, lon, chart.PLACIDUS, calc.DAY_NIGHT_FORMULA
    )


@fixture
def partner_objects():
    config = Config()
    lat, lon = [convert.string_to_dec(v) for v in ("38n35", "121w30")]
    jd = date.to_jd("2001-02-16 06:00", lat, lon)
    return ephemeris.get_objects(
        config.objects, jd, lat, lon, chart.PLACIDUS, calc.DAY_NIGHT_FORMULA
    )


def test_between(objects):
    a = aspect.between(
        objects[chart.SUN],
        objects[chart.MOON],
        same_chart=True,
        freeze_target_speeds=False,
    )
    assert a["active"] == chart.MOON
    assert a["passive"] == chart.SUN
    assert a["aspect"] == calc.SEXTILE
    assert a["difference"] <= a["orb"]
    assert math.ceil(a["difference"]) == -5  # astro.com rounds up
    assert a["distance"] - a["difference"] == calc.SEXTILE
    assert a["movement"] == calc.SEPARATIVE
    assert (
        a["condition"] == calc.ASSOCIATE
    )  # Not on astro.com report, can be ascertained visually


def test_for_object(objects):
    a = aspect.for_object(
        objects[chart.SUN], objects, same_chart=True, freeze_target_speeds=False
    )
    assert sorted(tuple(a.keys())) == sorted(
        (
            chart.ASC,
            chart.PART_OF_FORTUNE,
            chart.MOON,
            chart.MERCURY,
            chart.MARS,
            chart.SATURN,
            chart.PLUTO,
            chart.CHIRON,
        )
    )
    assert a[chart.ASC]["aspect"] == calc.SEXTILE
    assert a[chart.PART_OF_FORTUNE]["aspect"] == calc.CONJUNCTION
    assert a[chart.MOON]["aspect"] == calc.SEXTILE
    assert a[chart.MERCURY]["aspect"] == calc.CONJUNCTION
    assert a[chart.MARS]["aspect"] == calc.SEMISQUARE
    assert a[chart.SATURN]["aspect"] == calc.TRINE
    assert a[chart.PLUTO]["aspect"] == calc.SEMISEXTILE
    assert a[chart.CHIRON]["aspect"] == calc.SEMISEXTILE


def test_all(objects):
    all = aspect.all_by_object(objects)
    for index, aspect_list in all.items():
        for i, a in aspect_list.items():
            assert i in all
            assert index in all[i]
            assert a["aspect"] == all[i][index]["aspect"]


def test_by_type(objects):
    config = Config()
    config.aspects = [
        calc.CONJUNCTION,
        calc.OPPOSITION,
        calc.SQUARE,
        calc.TRINE,
        calc.SEXTILE,
    ]  # Copy astro.com's "only major aspects"
    by_type = aspect.all_by_type(objects, config)
    assert sorted(tuple(by_type.keys())) == sorted(
        (calc.CONJUNCTION, calc.OPPOSITION, calc.SQUARE, calc.TRINE, calc.SEXTILE)
    )


def test_synastry(objects, partner_objects):
    synastry = aspect.synastry(objects, partner_objects, freeze_target_speeds=False)
    # Due to the sheer number of aspects between 2 charts, we spot-check the sun against
    # astro.com
    sun_aspects = synastry[chart.SUN]
    assert chart.TRUE_NORTH_NODE in sun_aspects
    assert sun_aspects[chart.TRUE_NORTH_NODE]["aspect"] == calc.OPPOSITION
    assert chart.VENUS in sun_aspects
    assert sun_aspects[chart.VENUS]["aspect"] == calc.SQUARE
    assert chart.SATURN in sun_aspects
    assert sun_aspects[chart.SATURN]["aspect"] == calc.SESQUISQUARE
