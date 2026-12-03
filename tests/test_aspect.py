"""
This file is part of immanuel - (C) The Rift Lab
Author: Robert Davies (robert@theriftlab.com)


Aspect calculations are compared against those found by astro.com.
Where possible, astro.com's aspects table is the preferred source
of data, but the chart visual is also used to confirm data not in
the table.

"""

from functools import partial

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


def test_between():
    # Use our own figures here rather than test against astro.com, just to
    # ensure that all the important calculations are correctly calculated
    between = partial(aspect.between, same_chart=True, freeze_target_speeds=False)
    objects = {
        chart.SUN: {
            "index": chart.SUN,
            "lon": None,
            "speed": 1.0,
        },
        chart.MOON: {
            "index": chart.MOON,
            "lon": None,
            "speed": 13.0,
        },
        chart.MARS: {
            "index": chart.MARS,
            "lon": None,
            "speed": -0.3,
        },
        chart.SATURN: {
            "index": chart.SATURN,
            "lon": None,
            "speed": 0.05,
        },
    }
    # Conjunction movements
    objects[chart.SUN]["lon"] = 100.0
    objects[chart.MOON]["lon"] = 95.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["aspect"] == calc.CONJUNCTION
    assert a["active"] == chart.MOON
    assert a["passive"] == chart.SUN
    assert a["movement"] == calc.APPLICATIVE
    objects[chart.MOON]["lon"] = 105.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["movement"] == calc.SEPARATIVE
    # Opposition movements
    objects[chart.MOON]["lon"] = 275.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["aspect"] == calc.OPPOSITION
    assert a["active"] == chart.MOON
    assert a["passive"] == chart.SUN
    assert a["movement"] == calc.APPLICATIVE
    objects[chart.MOON]["lon"] = 285.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["movement"] == calc.SEPARATIVE
    # Retrograde movements
    objects[chart.MARS]["lon"] = 98.0
    objects[chart.SATURN]["lon"] = 100.0
    a = between(
        objects[chart.MARS],
        objects[chart.SATURN],
    )
    assert a["aspect"] == calc.CONJUNCTION
    assert a["active"] == chart.MARS
    assert a["passive"] == chart.SATURN
    assert a["movement"] == calc.SEPARATIVE
    objects[chart.MARS]["lon"] = 102.0
    a = between(
        objects[chart.MARS],
        objects[chart.SATURN],
    )
    assert a["movement"] == calc.APPLICATIVE
    # Speed up our planets to test the equal-speed active/passive tiebreaker
    objects[chart.MARS]["lon"] = 100.0
    objects[chart.MARS]["speed"] = 0.5
    objects[chart.SATURN]["lon"] = 162.0
    objects[chart.SATURN]["speed"] = 0.5
    a = between(
        objects[chart.MARS],
        objects[chart.SATURN],
    )
    assert a["active"] == chart.MARS
    assert a["passive"] == chart.SATURN
    assert a["movement"] == calc.SEPARATIVE
    objects[chart.MARS]["lon"] = 162.0
    objects[chart.SATURN]["lon"] = 100.0
    a = between(
        objects[chart.MARS],
        objects[chart.SATURN],
    )
    assert a["movement"] == calc.SEPARATIVE
    # Test exact orb & 360 normalizing
    objects[chart.SUN]["lon"] = 0.1
    objects[chart.MOON]["lon"] = 359.9
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["aspect"] == calc.CONJUNCTION
    assert a["movement"] == calc.EXACT
    objects[chart.SUN]["lon"] = 1.0
    objects[chart.MOON]["lon"] = 359.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["movement"] == calc.APPLICATIVE
    objects[chart.SUN]["lon"] = 359.0
    objects[chart.MOON]["lon"] = 1.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["movement"] == calc.SEPARATIVE
    # Test our target-chart freezing behavior
    objects[chart.MOON]["lon"] = 100.0
    objects[chart.SATURN]["lon"] = 95.0
    a = between(
        objects[chart.SATURN],
        objects[chart.MOON],
        freeze_target_speeds=True
    )
    assert a["active"] == chart.SATURN
    assert a["movement"] == calc.APPLICATIVE
    objects[chart.SATURN]["speed"] = -0.1
    a = between(
        objects[chart.SATURN],
        objects[chart.MOON],
        freeze_target_speeds=True
    )
    assert a["active"] == chart.SATURN
    assert a["movement"] == calc.SEPARATIVE
    a = between(
        objects[chart.SATURN],
        objects[chart.MOON],
        freeze_target_speeds=False
    )
    assert a["active"] == chart.MOON
    assert a["movement"] == calc.SEPARATIVE
    # Test associate and dissociate condition
    objects[chart.SUN]["lon"] = 0.0
    objects[chart.MOON]["lon"] = 89.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["condition"] == calc.DISSOCIATE
    objects[chart.MOON]["lon"] = 91.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
    )
    assert a["condition"] == calc.ASSOCIATE
    # Test predictable aspect priority
    config = Config()
    config.aspects = [
        calc.QUINCUNX,
        calc.BIQUINTILE,
    ]
    config.planet_orbs = {
        calc.QUINCUNX: 10.0,
        calc.BIQUINTILE: 10.0,
    }
    objects[chart.MOON]["lon"] = 147.0
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
        config=config,
    )
    assert a["aspect"] == calc.QUINCUNX
    config.aspects = [
        calc.BIQUINTILE,
        calc.QUINCUNX,
    ]
    a = between(
        objects[chart.SUN],
        objects[chart.MOON],
        config=config,
    )
    assert a["aspect"] == calc.BIQUINTILE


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
    # Check same_chart behavior
    assert chart.SUN not in a
    a = aspect.for_object(
        objects[chart.SUN], objects, same_chart=False, freeze_target_speeds=False
    )
    assert chart.SUN in a
    assert a[chart.SUN]["aspect"] == calc.CONJUNCTION


def test_all_by_object(objects):
    all = aspect.all_by_object(objects)
    for index, aspect_list in all.items():
        for i, a in aspect_list.items():
            assert i in all
            assert index in all[i]
            assert a["aspect"] == all[i][index]["aspect"]


def test_all_by_type(objects):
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
    # First check also covers the default same_chart=False arg
    assert chart.SUN in sun_aspects
    assert sun_aspects[chart.SUN]["aspect"] == calc.SEMISQUARE
    assert chart.TRUE_NORTH_NODE in sun_aspects
    assert sun_aspects[chart.TRUE_NORTH_NODE]["aspect"] == calc.OPPOSITION
    assert chart.VENUS in sun_aspects
    assert sun_aspects[chart.VENUS]["aspect"] == calc.SQUARE
    assert chart.SATURN in sun_aspects
    assert sun_aspects[chart.SATURN]["aspect"] == calc.SESQUISQUARE
    # Check a normally-disallowed pair aspect is included
    asc_aspects = synastry[chart.ASC]
    assert chart.MC in asc_aspects
    assert asc_aspects[chart.ASC]["aspect"] == calc.SEMISEXTILE
