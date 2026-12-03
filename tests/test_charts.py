"""
This file is part of immanuel - (C) The Rift Lab
Author: Robert Davies (robert@theriftlab.com)


Tests the main chart classes. Most of the underlying functionality
comes from the submodules which have their own tests, so this file
focuses on testing that the classes are working with and returning
the correct charts, rather than re-testing the minutiae of each of
their data. If all spot-checks for a given chart return true, then
we can safely assume we are looking at the correct chart and trust
that the rest of the underlying data is correct based on the tests
for the submodules.

"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import swisseph as swe
from pytest import fixture

from immanuel import charts
from immanuel.const import calc, chart, dignities, motions, names
from immanuel.settings import Config
from immanuel.support import wrap
from immanuel.tools import convert, sweph


@fixture
def dob():
    return "2000-01-01 10:00"


@fixture
def partner_dob():
    return "2001-02-16 06:00"


@fixture
def lat():
    return "32N43.0"


@fixture
def partner_lat():
    return "38N35.0"


@fixture
def lon():
    return "117W9.0"


@fixture
def partner_lon():
    return "121W30.0"


@fixture
def native(dob, lat, lon):
    return charts.Subject(dob, lat, lon)


@fixture
def partner(partner_dob, partner_lat, partner_lon):
    return charts.Subject(partner_dob, partner_lat, partner_lon)


@fixture
def julian_date():
    return 2451545.25  # 2000-01-01 18:00 UT


@fixture
def solar_return_year():
    return 2030


@fixture
def pdt():
    # We compare against astro.com which assumes UTC for progressions date
    # so we knock 8 hours off midnight 2023-06-21 to account for Pacific Time
    return "2025-06-20 17:00:00"


def test_subject(dob, lat, lon, native, julian_date):
    date_time = datetime.fromisoformat(f"{dob} -08:00")
    latitude, longitude = (convert.string_to_dec(v) for v in (lat, lon))
    assert native.date_time.year == date_time.year
    assert native.date_time.month == date_time.month
    assert native.date_time.day == date_time.day
    assert native.date_time.hour == date_time.hour
    assert native.date_time.minute == date_time.minute
    assert native.date_time.second == date_time.second
    assert native.latitude == latitude
    assert native.longitude == longitude
    assert not native.date_time_ambiguous
    assert native.julian_date == julian_date


def test_subject_time_state(dob, lat, lon):
    # Ambiguous time due to DST
    ambiguous_date_time = datetime(2022, 11, 6, 1, 30)
    ambiguous_native = charts.Subject(ambiguous_date_time, lat, lon)
    assert ambiguous_native.date_time_ambiguous
    # Unknown knocks our 10:00 time to noon
    unknown_time_native = charts.Subject(dob, lat, lon, time_status=chart.TIME_UNKNOWN)
    assert unknown_time_native.date_time.hour == 12
    assert unknown_time_native.date_time.minute == 0
    assert unknown_time_native.date_time.second == 0
    # Approximate doesn't change anything here
    approximate_time_native = charts.Subject(
        dob, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    assert approximate_time_native.date_time.hour == 10
    assert approximate_time_native.date_time.minute == 0
    assert approximate_time_native.date_time.second == 0


def test_wrapped_data(native):
    config = Config()
    config.objects.append(chart.PRE_NATAL_LUNAR_ECLIPSE)
    natal_chart = charts.Natal(native, config=config)
    swe_sun = swe.calc_ut(natal_chart.native.date_time.julian, swe.SUN)[0]
    # Angle
    longitude = natal_chart.objects[chart.SUN].longitude
    assert longitude.raw == swe_sun[0]
    assert longitude.formatted == "280°37'26\""
    assert longitude.direction == "+"
    assert longitude.degrees == 280
    assert longitude.minutes == 37
    assert longitude.seconds == 26
    # Aspect
    aspect = natal_chart.aspects[chart.SUN][chart.MOON]
    assert aspect.active == chart.MOON
    assert aspect.passive == chart.SUN
    assert aspect.type == names.ASPECTS[calc.SEXTILE]
    assert aspect.aspect == calc.SEXTILE
    assert aspect.orb == config.planet_orbs[calc.SEXTILE]
    assert type(aspect.distance) is wrap.Angle  # Tested separately, just ensure type
    assert type(aspect.difference) is wrap.Angle  # Tested separately, just ensure type
    # AspectCondition
    assert aspect.condition.associate
    assert not aspect.condition.dissociate
    assert aspect.condition.formatted == names.ASPECT_CONDITIONS[calc.ASSOCIATE]
    # AspectMovement
    assert not aspect.movement.applicative
    assert not aspect.movement.exact
    assert aspect.movement.separative
    assert aspect.movement.formatted == names.ASPECT_MOVEMENTS[calc.SEPARATIVE]
    # Coordinates
    assert (
        type(natal_chart.native.coordinates.latitude) is wrap.Angle
    )  # Tested separately, just ensure type
    assert (
        type(natal_chart.native.coordinates.longitude) is wrap.Angle
    )  # Tested separately, just ensure type
    # DateTime
    date_time = natal_chart.native.date_time
    assert type(date_time.datetime) is datetime
    assert date_time.timezone == "America/Los_Angeles"
    assert not date_time.ambiguous
    assert date_time.julian == 2451545.25
    assert date_time.deltat == swe.deltat(date_time.julian)
    assert date_time.sidereal_time == "16:54:13"
    # MoonPhase
    moon_phase = natal_chart.moon_phase
    assert not moon_phase.new_moon
    assert not moon_phase.waxing_crescent
    assert not moon_phase.first_quarter
    assert not moon_phase.waxing_gibbous
    assert not moon_phase.full_moon
    assert not moon_phase.disseminating
    assert moon_phase.third_quarter
    assert not moon_phase.balsamic
    assert moon_phase.formatted == names.MOON_PHASES[calc.THIRD_QUARTER]
    # Object
    sun = natal_chart.objects[chart.SUN]
    assert sun.index == chart.SUN
    assert sun.name == names.PLANETS[chart.SUN]
    assert sun.distance == swe_sun[2]
    assert sun.speed == swe_sun[3]
    assert not sun.out_of_bounds
    assert sun.in_sect
    assert sun.score == 3
    assert type(sun.latitude) is wrap.Angle  # Tested separately, just ensure type
    assert type(sun.longitude) is wrap.Angle  # Tested separately, just ensure type
    assert type(sun.sign_longitude) is wrap.Angle  # Tested separately, just ensure type
    assert type(sun.declination) is wrap.Angle  # Tested separately, just ensure type
    # ObjectType
    assert sun.type.index == chart.PLANET
    assert sun.type.name == names.OBJECTS[chart.PLANET]
    # Sign
    assert sun.sign.number == chart.CAPRICORN
    assert sun.sign.name == names.SIGNS[chart.CAPRICORN]
    assert sun.sign.element == names.ELEMENTS[chart.EARTH]
    assert sun.sign.modality == names.MODALITIES[chart.CARDINAL]
    # Decan
    assert sun.decan.number == chart.DECAN2
    assert sun.decan.name == names.DECANS[chart.DECAN2]
    # House
    assert sun.house.index == chart.HOUSE11
    assert sun.house.number == 11
    assert sun.house.name == names.HOUSES[chart.HOUSE11]
    # ObjectMovement
    assert sun.movement.direct
    assert not sun.movement.stationary
    assert not sun.movement.retrograde
    assert sun.movement.typical
    assert sun.movement.formatted == names.OBJECT_MOVEMENTS[motions.DIRECT]
    # DignityState
    assert not sun.dignities.ruler
    assert not sun.dignities.exalted
    assert not sun.dignities.triplicity_ruler
    assert not sun.dignities.term_ruler
    assert not sun.dignities.face_ruler
    assert not sun.dignities.mutual_reception_ruler
    assert not sun.dignities.mutual_reception_exalted
    assert sun.dignities.mutual_reception_triplicity_ruler
    assert not sun.dignities.mutual_reception_term_ruler
    assert not sun.dignities.mutual_reception_face_ruler
    assert not sun.dignities.detriment
    assert not sun.dignities.fall
    assert not sun.dignities.peregrine
    assert sun.dignities.formatted == [
        names.DIGNITIES[dignities.MUTUAL_RECEPTION_TRIPLICITY_RULER],
    ]
    # EclipseType
    eclipse = natal_chart.objects[chart.PRE_NATAL_LUNAR_ECLIPSE]
    assert not eclipse.eclipse_type.total
    assert not eclipse.eclipse_type.annular
    assert eclipse.eclipse_type.partial
    assert not eclipse.eclipse_type.annular_total
    assert not eclipse.eclipse_type.penumbral
    assert eclipse.eclipse_type.formatted == names.ECLIPSE_TYPES[chart.PARTIAL]
    assert (
        type(eclipse.date_time) is wrap.DateTime
    )  # Tested separately, just ensure type
    # Subject
    subject = natal_chart.native
    assert (
        type(subject.date_time) is wrap.DateTime
    )  # Tested separately, just ensure type
    assert (
        type(subject.coordinates) is wrap.Coordinates
    )  # Tested separately, just ensure type
    # Weightings
    weightings = natal_chart.weightings
    assert (
        type(weightings.elements) is wrap.Elements
    )  # Tested separately, just ensure type
    assert (
        type(weightings.modalities) is wrap.Modalities
    )  # Tested separately, just ensure type
    assert (
        type(weightings.quadrants) is wrap.Quadrants
    )  # Tested separately, just ensure type
    # Elements
    elements = natal_chart.weightings.elements
    assert type(elements.fire) is list
    assert type(elements.earth) is list
    assert type(elements.air) is list
    assert type(elements.water) is list
    # Modalities
    modalities = natal_chart.weightings.modalities
    assert type(modalities.cardinal) is list
    assert type(modalities.fixed) is list
    assert type(modalities.mutable) is list
    # Quadrants
    quadrants = natal_chart.weightings.quadrants
    assert type(quadrants.first) is list
    assert type(quadrants.second) is list
    assert type(quadrants.third) is list
    assert type(quadrants.fourth) is list


def test_wrapped_datetime_time_state(native, dob, lat, lon):
    # Special case here for all possible wrapped outputs
    natal_chart = charts.Natal(native)
    assert (
        str(natal_chart.native.date_time)
        == "Sat Jan 01 2000 10:00:00 America/Los_Angeles"
    )
    # Ambiguous time due to DST
    ambiguous_date_time = datetime(2022, 11, 6, 1, 30)
    ambiguous_native = charts.Subject(ambiguous_date_time, lat, lon)
    natal_chart = charts.Natal(ambiguous_native)
    assert (
        str(natal_chart.native.date_time)
        == "Sun Nov 06 2022 01:30:00 America/Los_Angeles (Ambiguous)"
    )
    # Unknown knocks our 10:00 time to noon
    unknown_time_native = charts.Subject(dob, lat, lon, time_status=chart.TIME_UNKNOWN)
    natal_chart = charts.Natal(unknown_time_native)
    assert (
        str(natal_chart.native.date_time)
        == "Sat Jan 01 2000 12:00:00 America/Los_Angeles (Unknown time)"
    )
    # Approximate keeps the passed time
    approximate_time_native = charts.Subject(
        dob, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    natal_chart = charts.Natal(approximate_time_native)
    assert (
        str(natal_chart.native.date_time)
        == "Sat Jan 01 2000 10:00:00 America/Los_Angeles (Approximate time)"
    )
    # Let's mix & match
    ambiguous_date_time = datetime(2022, 11, 6, 1, 30)
    ambiguous_native = charts.Subject(
        ambiguous_date_time, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    natal_chart = charts.Natal(ambiguous_native)
    assert (
        str(natal_chart.native.date_time)
        == "Sun Nov 06 2022 01:30:00 America/Los_Angeles (Ambiguous, Approximate time)"
    )


def test_natal(native, lat, lon):
    config = Config()
    natal_chart = charts.Natal(native, config=config)
    assert natal_chart.type == names.CHART_TYPES[chart.NATAL]
    assert (
        round(
            natal_chart.native.date_time.julian + natal_chart.native.date_time.deltat, 6
        )
        == 2451545.250739
    )
    assert natal_chart.native.date_time.timezone == "America/Los_Angeles"
    assert natal_chart.native.coordinates.latitude.formatted == lat
    assert natal_chart.native.coordinates.longitude.formatted == lon
    assert natal_chart.house_system == names.HOUSE_SYSTEMS[config.house_system]
    assert natal_chart.shape == names.CHART_SHAPES[calc.BOWL]
    assert len(natal_chart.aspect_patterns.t_square) == 1
    assert (
        (chart.MOON,) in natal_chart.aspect_patterns.t_square[0]
        and (chart.SATURN,) in natal_chart.aspect_patterns.t_square[0]
        and (chart.URANUS,) in natal_chart.aspect_patterns.t_square[0]
    )
    assert natal_chart.diurnal is True
    assert natal_chart.moon_phase.third_quarter is True
    # Spot-check for correct object positions against astro.com
    assert natal_chart.objects[chart.SUN].name == names.PLANETS[chart.SUN]
    assert natal_chart.objects[chart.SUN].sign.name == names.SIGNS[chart.CAPRICORN]
    assert natal_chart.objects[chart.SUN].sign_longitude.formatted == "10°37'26\""
    assert natal_chart.objects[chart.MOON].name == names.PLANETS[chart.MOON]
    assert natal_chart.objects[chart.MOON].sign.name == names.SIGNS[chart.SCORPIO]
    assert natal_chart.objects[chart.MOON].sign_longitude.formatted == "16°19'29\""
    assert (
        natal_chart.objects[chart.PART_OF_FORTUNE].name
        == names.POINTS[chart.PART_OF_FORTUNE]
    )
    assert (
        natal_chart.objects[chart.PART_OF_FORTUNE].sign.name
        == names.SIGNS[chart.CAPRICORN]
    )
    assert (
        natal_chart.objects[chart.PART_OF_FORTUNE].sign_longitude.formatted
        == "11°18'41\""
    )
    # Spot-check for correct object data against astro.com & Astro Gold
    assert natal_chart.objects[chart.SATURN].movement.retrograde is True
    assert natal_chart.objects[chart.MARS].dignities.peregrine is True
    assert natal_chart.objects[chart.MARS].score == -5
    # Spot-check for correct angle positions against astro.com
    assert natal_chart.objects[chart.ASC].name == names.ANGLES[chart.ASC]
    assert natal_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.PISCES]
    assert natal_chart.objects[chart.ASC].sign_longitude.formatted == "05°36'38\""
    assert natal_chart.objects[chart.MC].name == names.ANGLES[chart.MC]
    assert natal_chart.objects[chart.MC].sign.name == names.SIGNS[chart.SAGITTARIUS]
    assert natal_chart.objects[chart.MC].sign_longitude.formatted == "14°50'44\""
    # Spot-check for correct 2nd house position against astro.com
    assert natal_chart.houses[chart.HOUSE2].name == names.HOUSES[chart.HOUSE2]
    assert natal_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.ARIES]
    assert natal_chart.houses[chart.HOUSE2].sign_longitude.formatted == "17°59'40\""
    # Spot-check for correct aspects against astro.com
    assert chart.SUN in natal_chart.aspects
    assert chart.MOON in natal_chart.aspects[chart.SUN]
    assert natal_chart.aspects[chart.SUN][chart.MOON].aspect == calc.SEXTILE
    assert chart.MOON in natal_chart.aspects
    assert chart.SATURN in natal_chart.aspects[chart.MOON]
    assert natal_chart.aspects[chart.MOON][chart.SATURN].aspect == calc.OPPOSITION
    # Spot-check for correct weightings against astro.com
    assert chart.JUPITER in natal_chart.weightings.elements.fire
    assert chart.JUPITER in natal_chart.weightings.modalities.cardinal
    assert chart.JUPITER in natal_chart.weightings.quadrants.first


def test_solar_return(native, lat, lon, solar_return_year):
    config = Config()
    solar_return_chart = charts.SolarReturn(native, solar_return_year, config=config)
    assert solar_return_chart.type == names.CHART_TYPES[chart.SOLAR_RETURN]
    assert (
        round(
            solar_return_chart.native.date_time.julian
            + solar_return_chart.native.date_time.deltat,
            6,
        )
        == 2451545.250739
    )
    assert solar_return_chart.native.date_time.timezone == "America/Los_Angeles"
    assert (
        round(
            solar_return_chart.solar_return_date_time.julian
            + solar_return_chart.solar_return_date_time.deltat,
            6,
        )
        == 2462502.521823
    )
    assert solar_return_chart.solar_return_date_time.timezone == "America/Los_Angeles"
    assert solar_return_chart.native.coordinates.latitude.formatted == lat
    assert solar_return_chart.native.coordinates.longitude.formatted == lon
    assert solar_return_chart.house_system == names.HOUSE_SYSTEMS[config.house_system]
    assert solar_return_chart.shape == names.CHART_SHAPES[calc.LOCOMOTIVE]
    assert solar_return_chart.diurnal is True
    assert solar_return_chart.moon_phase.balsamic is True
    # Spot-check for correct object positions against astro.com
    assert solar_return_chart.objects[chart.SUN].name == names.PLANETS[chart.SUN]
    assert (
        solar_return_chart.objects[chart.SUN].sign.name == names.SIGNS[chart.CAPRICORN]
    )
    assert (
        solar_return_chart.objects[chart.SUN].sign_longitude.formatted == "10°37'26\""
    )

    assert solar_return_chart.objects[chart.MOON].name == names.PLANETS[chart.MOON]
    assert (
        solar_return_chart.objects[chart.MOON].sign.name == names.SIGNS[chart.SCORPIO]
    )
    assert (
        solar_return_chart.objects[chart.MOON].sign_longitude.formatted == "28°43'43\""
    )
    assert (
        solar_return_chart.objects[chart.PART_OF_FORTUNE].name
        == names.POINTS[chart.PART_OF_FORTUNE]
    )
    assert (
        solar_return_chart.objects[chart.PART_OF_FORTUNE].sign.name
        == names.SIGNS[chart.TAURUS]
    )
    assert (
        solar_return_chart.objects[chart.PART_OF_FORTUNE].sign_longitude.formatted
        == "24°41'28\""
    )
    # Spot-check for correct object data against astro.com & Astro Gold
    assert solar_return_chart.objects[chart.SATURN].movement.retrograde is True
    assert solar_return_chart.objects[chart.MARS].dignities.peregrine is True
    assert solar_return_chart.objects[chart.MARS].score == -5
    # Spot-check for correct angle positions against astro.com
    assert solar_return_chart.objects[chart.ASC].name == names.ANGLES[chart.ASC]
    assert solar_return_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.CANCER]
    assert (
        solar_return_chart.objects[chart.ASC].sign_longitude.formatted == "06°35'11\""
    )
    assert solar_return_chart.objects[chart.MC].name == names.ANGLES[chart.MC]
    assert solar_return_chart.objects[chart.MC].sign.name == names.SIGNS[chart.PISCES]
    assert solar_return_chart.objects[chart.MC].sign_longitude.formatted == "20°21'06\""
    # Spot-check for correct 2nd house position against astro.com
    assert solar_return_chart.houses[chart.HOUSE2].name == names.HOUSES[chart.HOUSE2]
    assert (
        solar_return_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.CANCER]
    )
    assert (
        solar_return_chart.houses[chart.HOUSE2].sign_longitude.formatted == "28°17'34\""
    )
    # Spot-check for correct aspects against astro.com
    assert chart.SUN in solar_return_chart.aspects
    assert chart.SATURN in solar_return_chart.aspects[chart.SUN]
    assert solar_return_chart.aspects[chart.SUN][chart.SATURN].aspect == calc.TRINE
    assert chart.MOON in solar_return_chart.aspects
    assert chart.NEPTUNE in solar_return_chart.aspects[chart.MOON]
    assert solar_return_chart.aspects[chart.MOON][chart.NEPTUNE].aspect == calc.TRINE
    # Spot-check for correct weightings against astro.com
    assert chart.JUPITER in solar_return_chart.weightings.elements.water
    assert chart.JUPITER in solar_return_chart.weightings.modalities.fixed
    assert chart.JUPITER in solar_return_chart.weightings.quadrants.second


def test_progressed(native, lat, lon, pdt):
    config = Config()
    config.mc_progression_method = calc.NAIBOD
    progressed_chart = charts.Progressed(native, pdt, config=config)
    assert progressed_chart.type == names.CHART_TYPES[chart.PROGRESSED]
    assert (
        progressed_chart.progression_method
        == names.PROGRESSION_METHODS[config.mc_progression_method]
    )
    assert (
        round(
            progressed_chart.native.date_time.julian
            + progressed_chart.native.date_time.deltat,
            6,
        )
        == 2451545.250739
    )
    assert progressed_chart.native.date_time.timezone == "America/Los_Angeles"
    assert progressed_chart.progression_date_time.timezone == "America/Los_Angeles"
    pdt_utc = progressed_chart.progression_date_time.datetime.astimezone(
        ZoneInfo("UTC")
    )
    assert (pdt_utc.year, pdt_utc.month, pdt_utc.day, pdt_utc.hour) == (2025, 6, 21, 0)
    # Progressed date tested against astro.com
    assert (
        round(
            progressed_chart.progressed_date_time.julian
            + progressed_chart.progressed_date_time.deltat,
            6,
        )
        == 2451570.719456
    )
    assert progressed_chart.progressed_date_time.timezone == "America/Los_Angeles"
    # Ensure coords have been converted back into correct string
    assert progressed_chart.native.coordinates.latitude.formatted == lat
    assert progressed_chart.native.coordinates.longitude.formatted == lon
    assert progressed_chart.house_system == names.HOUSE_SYSTEMS[config.house_system]
    assert progressed_chart.shape == names.CHART_SHAPES[calc.LOCOMOTIVE]
    assert progressed_chart.diurnal is True
    assert progressed_chart.moon_phase.disseminating is True
    # Spot-check for correct object positions against astro.com
    assert progressed_chart.objects[chart.SUN].name == names.PLANETS[chart.SUN]
    assert progressed_chart.objects[chart.SUN].sign.name == names.SIGNS[chart.AQUARIUS]
    assert progressed_chart.objects[chart.SUN].sign_longitude.formatted == "06°33'41\""
    assert progressed_chart.objects[chart.MOON].name == names.PLANETS[chart.MOON]
    assert progressed_chart.objects[chart.MOON].sign.name == names.SIGNS[chart.LIBRA]
    assert progressed_chart.objects[chart.MOON].sign_longitude.formatted == "23°50'57\""
    assert (
        progressed_chart.objects[chart.PART_OF_FORTUNE].name
        == names.POINTS[chart.PART_OF_FORTUNE]
    )
    assert (
        progressed_chart.objects[chart.PART_OF_FORTUNE].sign.name
        == names.SIGNS[chart.CAPRICORN]
    )
    assert (
        progressed_chart.objects[chart.PART_OF_FORTUNE].sign_longitude.formatted
        == "00°17'45\""
    )
    # Spot-check for correct object data against Astro Gold
    assert progressed_chart.objects[chart.SUN].dignities.detriment is True
    assert progressed_chart.objects[chart.SUN].dignities.peregrine is True
    assert progressed_chart.objects[chart.SUN].score == -10
    # Spot-check for correct angle positions against astro.com
    assert progressed_chart.objects[chart.ASC].name == names.ANGLES[chart.ASC]
    assert progressed_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.ARIES]
    assert progressed_chart.objects[chart.ASC].sign_longitude.formatted == "13°00'29\""
    assert progressed_chart.objects[chart.MC].name == names.ANGLES[chart.MC]
    assert progressed_chart.objects[chart.MC].sign.name == names.SIGNS[chart.CAPRICORN]
    assert progressed_chart.objects[chart.MC].sign_longitude.formatted == "07°57'07\""
    # Spot-check for correct 2nd house position against astro.com
    assert progressed_chart.houses[chart.HOUSE2].name == names.HOUSES[chart.HOUSE2]
    assert progressed_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.TAURUS]
    assert (
        progressed_chart.houses[chart.HOUSE2].sign_longitude.formatted == "18°52'16\""
    )
    # Spot-check for correct aspects against astro.com
    assert chart.SUN in progressed_chart.aspects
    assert chart.SATURN in progressed_chart.aspects[chart.SUN]
    assert progressed_chart.aspects[chart.SUN][chart.SATURN].aspect == calc.SQUARE
    assert chart.MOON in progressed_chart.aspects
    assert chart.URANUS in progressed_chart.aspects[chart.MOON]
    assert progressed_chart.aspects[chart.MOON][chart.URANUS].aspect == calc.TRINE
    # Spot-check for correct weightings against astro.com
    assert chart.VENUS in progressed_chart.weightings.elements.earth
    assert chart.VENUS in progressed_chart.weightings.modalities.cardinal
    assert chart.VENUS in progressed_chart.weightings.quadrants.third
    # Check pointing aspects to natal have made aspecting objects active
    natal_chart = charts.Natal(native)
    progressed_chart = charts.Progressed(native, pdt, aspects_to=natal_chart)
    for index, aspect_list in progressed_chart.aspects.items():
        for aspected_index, aspect in aspect_list.items():
            assert aspect.active == index
            assert aspect.passive == aspected_index


def test_composite(native, lat, lon, partner, partner_lat, partner_lon):
    config = Config()
    composite_chart = charts.Composite(native, partner, config=config)
    assert composite_chart.type == names.CHART_TYPES[chart.COMPOSITE]
    assert (
        round(
            composite_chart.native.date_time.julian
            + composite_chart.native.date_time.deltat,
            6,
        )
        == 2451545.250739
    )
    assert composite_chart.native.date_time.timezone == "America/Los_Angeles"
    assert (
        round(
            composite_chart.partner.date_time.julian
            + composite_chart.partner.date_time.deltat,
            6,
        )
        == 2451957.084075
    )
    assert composite_chart.partner.date_time.timezone == "America/Los_Angeles"
    assert composite_chart.native.coordinates.latitude.formatted == lat
    assert composite_chart.native.coordinates.longitude.formatted == lon
    assert composite_chart.partner.coordinates.latitude.formatted == partner_lat
    assert composite_chart.partner.coordinates.longitude.formatted == partner_lon
    assert composite_chart.house_system == names.HOUSE_SYSTEMS[config.house_system]
    assert composite_chart.diurnal is True
    assert composite_chart.moon_phase.third_quarter is True
    # Spot-check for correct object positions against astro.com
    assert composite_chart.objects[chart.ASC].name == names.ANGLES[chart.ASC]
    assert composite_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.ASC].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.objects[chart.SUN].name == names.PLANETS[chart.SUN]
    assert composite_chart.objects[chart.SUN].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.SUN].sign_longitude.formatted == "04°17'35\""
    assert composite_chart.objects[chart.MOON].name == names.PLANETS[chart.MOON]
    assert (
        composite_chart.objects[chart.MOON].sign.name == names.SIGNS[chart.SAGITTARIUS]
    )
    assert composite_chart.objects[chart.MOON].sign_longitude.formatted == "00°22'35\""
    assert (
        composite_chart.objects[chart.PART_OF_FORTUNE].name
        == names.POINTS[chart.PART_OF_FORTUNE]
    )
    assert (
        composite_chart.objects[chart.PART_OF_FORTUNE].sign.name
        == names.SIGNS[chart.PISCES]
    )
    assert (
        composite_chart.objects[chart.PART_OF_FORTUNE].sign_longitude.formatted
        == "01°03'58\""
    )
    # Spot-check for correct object data against Astro Gold
    assert composite_chart.objects[chart.SUN].dignities.detriment is True
    assert composite_chart.objects[chart.SUN].dignities.peregrine is True
    assert composite_chart.objects[chart.SUN].score == -10
    # Spot-check for correct angle positions against astro.com
    assert composite_chart.objects[chart.ASC].name == names.ANGLES[chart.ASC]
    assert composite_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.ASC].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.objects[chart.MC].name == names.ANGLES[chart.MC]
    assert composite_chart.objects[chart.MC].sign.name == names.SIGNS[chart.SAGITTARIUS]
    assert composite_chart.objects[chart.MC].sign_longitude.formatted == "06°07'28\""
    # Spot-check for correct 2nd house position against astro.com
    assert composite_chart.houses[chart.HOUSE2].name == names.HOUSES[chart.HOUSE2]
    assert composite_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.ARIES]
    assert composite_chart.houses[chart.HOUSE2].sign_longitude.formatted == "05°32'57\""
    # Spot-check for correct aspects against astro.com
    assert chart.SUN in composite_chart.aspects
    assert chart.MOON in composite_chart.aspects[chart.SUN]
    assert composite_chart.aspects[chart.SUN][chart.MOON].aspect == calc.SEXTILE
    assert chart.MOON in composite_chart.aspects
    assert chart.VENUS in composite_chart.aspects[chart.MOON]
    assert composite_chart.aspects[chart.MOON][chart.VENUS].aspect == calc.SEXTILE
    # Spot-check for correct weightings against astro.com
    assert chart.JUPITER in composite_chart.weightings.elements.earth
    assert chart.JUPITER in composite_chart.weightings.modalities.fixed
    assert chart.JUPITER in composite_chart.weightings.quadrants.first
    # Ensure more quirky house systems work
    config.house_system = chart.EQUAL
    composite_chart = charts.Composite(native, partner, config=config)
    assert composite_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.ASC].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.objects[chart.ASC].declination.formatted == "-14°21'10\""
    assert composite_chart.objects[chart.MC].sign.name == names.SIGNS[chart.SAGITTARIUS]
    assert composite_chart.objects[chart.MC].sign_longitude.formatted == "06°07'28\""
    assert composite_chart.objects[chart.MC].declination.formatted == "-21°19'44\""
    assert composite_chart.houses[chart.HOUSE1].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.houses[chart.HOUSE1].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.houses[chart.HOUSE1].declination.formatted == "-14°21'10\""
    assert composite_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.PISCES]
    assert composite_chart.houses[chart.HOUSE2].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.houses[chart.HOUSE2].declination.formatted == "-03°23'27\""
    config.house_system = chart.VEHLOW_EQUAL
    composite_chart = charts.Composite(native, partner, config=config)
    assert composite_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.ASC].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.objects[chart.ASC].declination.formatted == "-14°21'10\""
    assert composite_chart.objects[chart.MC].sign.name == names.SIGNS[chart.SAGITTARIUS]
    assert composite_chart.objects[chart.MC].sign_longitude.formatted == "06°07'28\""
    assert composite_chart.objects[chart.MC].declination.formatted == "-21°19'44\""
    assert composite_chart.houses[chart.HOUSE1].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.houses[chart.HOUSE1].sign_longitude.formatted == "06°26'55\""
    assert composite_chart.houses[chart.HOUSE1].declination.formatted == "-18°39'36\""
    assert composite_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.PISCES]
    assert composite_chart.houses[chart.HOUSE2].sign_longitude.formatted == "06°26'55\""
    assert composite_chart.houses[chart.HOUSE2].declination.formatted == "-09°08'42\""
    config.house_system = chart.WHOLE_SIGN
    composite_chart = charts.Composite(native, partner, config=config)
    assert composite_chart.objects[chart.ASC].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.objects[chart.ASC].sign_longitude.formatted == "21°26'55\""
    assert composite_chart.objects[chart.ASC].declination.formatted == "-14°21'10\""
    assert composite_chart.objects[chart.MC].sign.name == names.SIGNS[chart.SAGITTARIUS]
    assert composite_chart.objects[chart.MC].sign_longitude.formatted == "06°07'28\""
    assert composite_chart.objects[chart.MC].declination.formatted == "-21°19'44\""
    assert composite_chart.houses[chart.HOUSE1].sign.name == names.SIGNS[chart.AQUARIUS]
    assert composite_chart.houses[chart.HOUSE1].sign_longitude.formatted == "00°00'00\""
    assert composite_chart.houses[chart.HOUSE1].declination.formatted == "-20°08'58\""
    assert composite_chart.houses[chart.HOUSE2].sign.name == names.SIGNS[chart.PISCES]
    assert composite_chart.houses[chart.HOUSE2].sign_longitude.formatted == "00°00'00\""
    assert composite_chart.houses[chart.HOUSE2].declination.formatted == "-11°28'17\""
    config.house_system = chart.PLACIDUS


def test_transits(native, lat, lon):
    config = Config()
    transits_chart = charts.Transits(lat, lon, config=config)
    assert transits_chart.type == names.CHART_TYPES[chart.TRANSITS]
    assert transits_chart.native.coordinates.latitude.formatted == lat
    assert transits_chart.native.coordinates.longitude.formatted == lon
    assert transits_chart.house_system == names.HOUSE_SYSTEMS[config.house_system]
    default_transits_chart = charts.Transits()
    assert (
        default_transits_chart.native.coordinates.latitude.raw
        == config.default_latitude
    )
    assert (
        default_transits_chart.native.coordinates.longitude.raw
        == config.default_longitude
    )
    # Check houses_for_aspected
    native_chart = charts.Natal(native)
    native_houses_transits_chart = charts.Transits(
        lat, lon, aspects_to=native_chart, houses_for_aspected=True
    )
    assert [str(h) for h in native_chart.houses.values()] == [
        str(h) for h in native_houses_transits_chart.houses.values()
    ]
    transit_houses_transits_chart = charts.Transits(lat, lon, aspects_to=native_chart)
    assert [str(h) for h in native_chart.houses.values()] != [
        str(h) for h in transit_houses_transits_chart.houses.values()
    ]
    # Check pointing aspects to natal have made aspecting objects active
    for index, aspect_list in native_houses_transits_chart.aspects.items():
        for aspected_index, aspect in aspect_list.items():
            assert aspect.active == index
            assert aspect.passive == aspected_index


def test_synastry(native, partner):
    partner_chart = charts.Natal(partner)
    native_chart = charts.Natal(native, aspects_to=partner_chart)
    # Spot-check for correct aspects against astro.com
    assert chart.SUN in native_chart.aspects
    assert chart.VENUS in native_chart.aspects[chart.SUN]
    assert native_chart.aspects[chart.SUN][chart.VENUS].aspect == calc.SQUARE
    assert chart.MOON in native_chart.aspects
    assert chart.MERCURY in native_chart.aspects[chart.MOON]
    assert native_chart.aspects[chart.MOON][chart.MERCURY].aspect == calc.SQUARE
    # Spot-check house_for() against astro.com
    assert native_chart.house_for(partner_chart.objects[chart.SUN]) == chart.HOUSE12
    assert partner_chart.house_for(native_chart.objects[chart.SUN]) == chart.HOUSE11
    assert native_chart.house_for(partner_chart.objects[chart.MOON]) == chart.HOUSE9
    assert partner_chart.house_for(native_chart.objects[chart.MOON]) == chart.HOUSE9


def test_unknown_and_approximate_times_drop_data(dob, lat, lon):
    approximate_time_native = charts.Subject(
        dob, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    unknown_time_native = charts.Subject(dob, lat, lon, time_status=chart.TIME_UNKNOWN)
    natal_charts = (
        charts.Natal(approximate_time_native),
        charts.Natal(unknown_time_native),
    )
    for natal_chart in natal_charts:
        assert not hasattr(natal_chart, "house_system")
        assert not hasattr(natal_chart, "diurnal")
        assert not hasattr(natal_chart, "houses")


def test_unknown_and_approximate_times_drop_objects(dob, lat, lon):
    approximate_time_native = charts.Subject(
        dob, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    unknown_time_native = charts.Subject(dob, lat, lon, time_status=chart.TIME_UNKNOWN)
    natal_charts = (
        charts.Natal(approximate_time_native),
        charts.Natal(unknown_time_native),
    )
    for natal_chart in natal_charts:
        for index in natal_chart.objects:
            assert sweph.type_of(index) not in chart.TIME_DEPENDENT_TYPES
            assert index not in chart.TIME_DEPENDENT_POINTS


def test_unknown_and_approximate_times_propagate(native, dob, lat, lon):
    # Solar returns
    solar_return_chart = charts.SolarReturn(native, 2026)
    assert hasattr(solar_return_chart.solar_return_date_time, "sidereal_time")
    approximate_time_native = charts.Subject(
        dob, lat, lon, time_status=chart.TIME_APPROXIMATE
    )
    approximate_solar_return_chart = charts.SolarReturn(approximate_time_native, 2026)
    assert not hasattr(
        approximate_solar_return_chart.solar_return_date_time, "sidereal_time"
    )
    unknown_time_native = charts.Subject(dob, lat, lon, time_status=chart.TIME_UNKNOWN)
    unknown_solar_return_chart = charts.SolarReturn(unknown_time_native, 2026)
    assert not hasattr(
        unknown_solar_return_chart.solar_return_date_time, "sidereal_time"
    )

    # Secondary progressions
    progression_date = datetime(2026, 1, 1)
    progressed_chart = charts.Progressed(native, progression_date)
    assert hasattr(progressed_chart.progressed_date_time, "sidereal_time")
    approximate_progressed_chart = charts.Progressed(
        approximate_time_native, progression_date
    )
    assert not hasattr(
        approximate_progressed_chart.progressed_date_time, "sidereal_time"
    )
    unknown_progressed_chart = charts.Progressed(unknown_time_native, progression_date)
    assert not hasattr(unknown_progressed_chart.progressed_date_time, "sidereal_time")


def test_unknown_and_approximate_times_with_sect():
    # Courtesy of https://github.com/theriftlab/immanuel-python/issues/31
    # I've stolen their night chart use case to test this behavior is behaving
    natal = charts.Natal(
        charts.Subject("2001-03-21 23:59", -33.87, 151.21, timezone="Australia/Sydney")
    )
    assert hasattr(natal.objects[chart.SUN], "in_sect")
    assert hasattr(natal.objects[chart.MOON], "in_sect")
    assert not natal.objects[chart.SUN].in_sect
    assert natal.objects[chart.MOON].in_sect
    # Same chart with approximate time
    natal = charts.Natal(
        charts.Subject(
            "2001-03-21 23:59",
            -33.87,
            151.21,
            timezone="Australia/Sydney",
            time_status=chart.TIME_APPROXIMATE,
        )
    )
    assert not hasattr(natal.objects[chart.SUN], "in_sect")
    assert not hasattr(natal.objects[chart.MOON], "in_sect")
    # Same chart with unknown time
    natal = charts.Natal(
        charts.Subject(
            "2001-03-21 23:59",
            -33.87,
            151.21,
            timezone="Australia/Sydney",
            time_status=chart.TIME_UNKNOWN,
        )
    )
    assert not hasattr(natal.objects[chart.SUN], "in_sect")
    assert not hasattr(natal.objects[chart.MOON], "in_sect")


def test_polar_angles():
    # Courtesy of https://github.com/theriftlab/immanuel-python/issues/32
    # Take Tromsø subject from GH issue
    lat, lon = 69.6492, 18.9553
    native = charts.Subject("1988-12-21 09:00", lat, lon, timezone="Europe/Oslo")
    config = charts.Config()
    config.house_system = chart.WHOLE_SIGN
    # This will throw an exception if a non-polar-friendly
    # house system is still being used under the hood somewhere
    charts.Natal(native, config=config)
    # This will throw an exception because Placidus can't cope this far north
    config.house_system = chart.PLACIDUS
    with pytest.raises(ValueError):
        charts.Natal(native, config=config)
