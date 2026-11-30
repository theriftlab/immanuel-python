"""
This file is part of immanuel - (C) The Rift Lab
Author: Robert Davies (robert@theriftlab.com)


The actual user-facing chart classes are contained in this module. Each
chart class is easily serializable using the ToJSON class. Each chart type
is instantiated by passing an instance of Subject, apart from Transits,
which assumes the current moment and optionally takes a pair of coordinates
for house calculations. These will fall back to those specified in the default
or passed config if they are not required.

Instead of a dedicated synastry chart, the optional aspects_to parameter
in each chart type's constructor takes another Chart instance and forms its
aspects to the planets in that chart rather than its own. An additional
houses_for_aspected boolean is available on the Transits chart to use the
houses of the passed aspects_to chart.

For subjects with an unknown or approximate time the chart will drop houses,
time-sensitive chart objects, sect calculation, and sect-based dignities.

"""

from __future__ import annotations

import json
from datetime import datetime

from immanuel.const import chart, data, names
from immanuel.reports import aspect, dignity, pattern, weighting
from immanuel.settings import DEFAULTS, Config, FrozenConfig
from immanuel.support import wrap
from immanuel.support.localize import localize as _
from immanuel.support.serialize import ToJSON
from immanuel.support.subject import Subject
from immanuel.tools import (
    condition,
    convert,
    date,
    ephemeris,
    forecast,
    midpoint,
    orbit,
    position,
)


class Chart:
    """Base chart class. This acts as an abstract class for the actual chart
    classes to inherit from."""

    _wrap_functions: dict = {}

    def __init__(
        self,
        type: int,
        aspects_to: Chart | None = None,
        config: Config = DEFAULTS,
    ) -> None:
        self.type = _(names.CHART_TYPES[type], config.locale)
        self._type = type
        self._aspects_to = aspects_to
        self._config = (
            config if isinstance(config, FrozenConfig) else FrozenConfig(config)
        )
        self._native: Subject
        self._obliquity: float
        self._diurnal: bool | None = None
        self._moon_phase: int
        self._triad: dict = {
            chart.SUN: None,
            chart.MOON: None,
            chart.ASC: None,
        }
        self._objects: dict
        self._houses: dict = {}
        self._aspects: dict
        self._wrap_functions = {
            data.NATIVE: self.wrap_native,
            data.HOUSE_SYSTEM: self.wrap_house_system,
            data.SHAPE: self.wrap_shape,
            data.ASPECT_PATTERNS: self.wrap_aspect_patterns,
            data.DIURNAL: self.wrap_diurnal,
            data.MOON_PHASE: self.wrap_moon_phase,
            data.OBJECTS: self.wrap_objects,
            data.ASPECTS: self.wrap_aspects,
            data.HOUSES: self.wrap_houses,
            data.WEIGHTINGS: self.wrap_weightings,
        } | self._wrap_functions
        self.generate()
        self.set_aspects()
        self.wrap()

    @property
    def _time_known(self) -> bool:
        """Determines whether we should calculate houses & angles
        and all the things that depends on them."""
        return self._native.time_status == chart.TIME_KNOWN

    @property
    def _object_list(self) -> list:
        """Returns our config's requested chart objects with any time-dependent
        entries removed for unknown or approximate subject times."""
        if self._time_known:
            return self._config.objects
        return [
            index
            for index in self._config.objects
            if ephemeris.type_of(index) not in chart.TIME_DEPENDENT_TYPES
            and index not in chart.TIME_DEPENDENT_POINTS
        ]

    def house_for(self, object: wrap.Object) -> int:
        """Returns the index of the house where any passed arbitrary object
        would appear in the current chart. Useful for synastries and
        transit charts."""
        if not self._time_known:
            raise ValueError("Chart has no houses without a known time.")
        return position.house(object.longitude.raw, self._houses)["index"]

    def generate(self) -> None:
        """Generating the raw data is each descendant class's
        responsibility."""
        pass

    def set_aspects(self) -> None:
        """Set the chart's aspects based on the generated data. Since this is
        step common to all chart types, we do it in the base class."""
        self._aspects = (
            aspect.all_by_object(self._objects, self._config)
            if self._aspects_to is None
            else aspect.synastry(
                self._objects,
                self._aspects_to._objects,
                freeze_target_speeds=self._type in (chart.TRANSITS, chart.PROGRESSED),
                config=self._config,
            )
        )

    def wrap(self) -> None:
        """Loop through the required data and wrap each one with a custom
        function."""
        for index in self._config.chart_data[self._type]:
            if not self._time_known and index in data.TIME_DEPENDENT:
                continue
            if wrap := self._wrap_functions.get(index):
                wrap()

    # Base class provides wrappers for properties common to all classes.
    def wrap_native(self) -> None:
        self.native = wrap.Subject(self._native, config=self._config)

    def wrap_house_system(self) -> None:
        self.house_system = _(
            names.HOUSE_SYSTEMS[self._config.house_system], self._config.locale
        )

    def wrap_shape(self) -> None:
        self.shape = _(
            names.CHART_SHAPES[pattern.chart_shape(self._objects, config=self._config)],
            self._config.locale,
        )

    def wrap_aspect_patterns(self) -> None:
        self.aspect_patterns = wrap.AspectPatterns(
            pattern.aspect_patterns(self._aspects, config=self._config)
            if self._aspects_to is None
            else {},
            config=self._config,
        )

    def wrap_diurnal(self) -> None:
        self.diurnal = self._diurnal

    def wrap_moon_phase(self) -> None:
        self.moon_phase = wrap.MoonPhase(self._moon_phase, config=self._config)

    def wrap_objects(self) -> None:
        self.objects = {}
        # We can only calculate all dignities accurately if we have all planets present
        calculate_dignities = all(planet in self._objects for planet in chart.PLANETS)
        is_daytime = self._diurnal if self._time_known else None

        for index, object in self._objects.items():
            house = (
                position.house(
                    object=object,
                    houses=self._houses,
                )
                if self._time_known
                else None
            )
            out_of_bounds = condition.is_object_out_of_bounds(
                object=object,
                obliquity=self._obliquity,
            )
            in_sect = (
                condition.is_object_in_sect(
                    object=object,
                    is_daytime=is_daytime,
                    sun=self._triad[chart.SUN],
                )
                if self._time_known and is_daytime is not None
                else None
            )
            dignity_state = (
                dignity.all(
                    object=object,
                    objects=self._objects,
                    is_daytime=is_daytime,
                    config=self._config,
                )
                if calculate_dignities and object["type"] == chart.PLANET
                else None
            )
            date_time = (
                date.to_datetime(
                    dt=object["jd"],
                    lat=self._native.latitude,
                    lon=self._native.longitude,
                    offset=self._native.timezone_offset,
                    time_zone=self._native.timezone,
                )
                if "jd" in object
                else None
            )
            self.objects[index] = wrap.Object(
                object=object,
                date_time=date_time,
                house=house,
                out_of_bounds=out_of_bounds,
                in_sect=in_sect,
                dignity_state=dignity_state,
                config=self._config,
            )

    def wrap_houses(self) -> None:
        self.houses = {
            index: wrap.Object(object=house, config=self._config)
            for index, house in self._houses.items()
        }

    def wrap_aspects(self) -> None:
        def resolve_object_name(index: int) -> str:
            object = self._objects.get(index) or (
                self._aspects_to and self._aspects_to._objects.get(index)
            )
            return object["name"] if object else ""

        self.aspects = {
            index: {
                object_index: wrap.Aspect(
                    aspect=object_aspect,
                    active_name=resolve_object_name(object_aspect["active"]),
                    passive_name=resolve_object_name(object_aspect["passive"]),
                    config=self._config,
                )
                for object_index, object_aspect in aspect_list.items()
            }
            for index, aspect_list in self._aspects.items()
        }

    def wrap_weightings(self) -> None:
        self.weightings = wrap.Weightings(
            elements=weighting.elements(self._objects),
            modalities=weighting.modalities(self._objects),
            quadrants=(
                weighting.quadrants(self._objects, self._houses)
                if self._time_known
                else None
            ),
            config=self._config,
        )

    def to_json(self, **kwargs) -> str:
        return json.dumps(self, cls=ToJSON, **kwargs)


class Natal(Chart):
    """Standard natal chart generates data straight from the passed
    native information."""

    def __init__(
        self,
        native: Subject,
        aspects_to: Chart | None = None,
        config: Config = DEFAULTS,
    ) -> None:
        self._native = native
        super().__init__(chart.NATAL, aspects_to, config)

    def generate(self) -> None:
        self._obliquity = orbit.earth_obliquity(self._native.julian_date)
        self._triad[chart.SUN] = ephemeris.get_planet(
            chart.SUN, self._native.julian_date
        )
        self._triad[chart.MOON] = ephemeris.get_planet(
            chart.MOON, self._native.julian_date
        )
        if self._time_known:
            self._triad[chart.ASC] = ephemeris.get_angle(
                index=chart.ASC,
                jd=self._native.julian_date,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )
            self._diurnal = condition.is_daytime_from(
                self._triad[chart.SUN], self._triad[chart.ASC]
            )
        self._moon_phase = condition.moon_phase_from(
            self._triad[chart.SUN], self._triad[chart.MOON]
        )
        self._objects = ephemeris.get_objects(
            object_list=self._object_list,
            jd=self._native.julian_date,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        if self._time_known:
            self._houses = ephemeris.get_houses(
                jd=self._native.julian_date,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )


class SolarReturn(Chart):
    """Solar return chart for the given year."""

    def __init__(
        self,
        native: Subject,
        year: int,
        aspects_to: Chart | None = None,
        config: Config = DEFAULTS,
    ) -> None:
        self._native = native
        self._solar_return_year = year
        self._wrap_functions = {
            data.SOLAR_RETURN_YEAR: self.wrap_solar_return_year,
            data.SOLAR_RETURN_DATE_TIME: self.wrap_solar_return_date_time,
        }
        super().__init__(chart.SOLAR_RETURN, aspects_to, config)

    def generate(self) -> None:
        self._solar_return_jd = forecast.solar_return(
            self._native.julian_date, self._solar_return_year
        )
        self._obliquity = orbit.earth_obliquity(self._solar_return_jd)
        self._solar_return_armc = (
            ephemeris.get_angle(
                index=chart.ARMC,
                jd=self._solar_return_jd,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )
            if self._time_known
            else None
        )
        self._triad[chart.SUN] = ephemeris.get_planet(chart.SUN, self._solar_return_jd)
        self._triad[chart.MOON] = ephemeris.get_planet(
            chart.MOON, self._solar_return_jd
        )
        if self._time_known:
            self._triad[chart.ASC] = ephemeris.get_angle(
                index=chart.ASC,
                jd=self._solar_return_jd,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )
            self._diurnal = condition.is_daytime_from(
                self._triad[chart.SUN], self._triad[chart.ASC]
            )
        self._moon_phase = condition.moon_phase_from(
            self._triad[chart.SUN], self._triad[chart.MOON]
        )
        self._objects = ephemeris.get_objects(
            object_list=self._object_list,
            jd=self._solar_return_jd,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        if self._time_known:
            self._houses = ephemeris.get_houses(
                jd=self._solar_return_jd,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )

    def wrap_solar_return_year(self) -> None:
        self.solar_return_year = self._solar_return_year

    def wrap_solar_return_date_time(self) -> None:
        self.solar_return_date_time = wrap.DateTime(
            dt=self._solar_return_jd,
            armc=self._solar_return_armc,
            latitude=self._native.latitude,
            longitude=self._native.longitude,
            offset=self._native.timezone_offset,
            timezone=self._native.timezone,
            time_status=self._native.time_status,
            config=self._config,
        )


class Progressed(Chart):
    """Secondary progression chart uses the MC progression method from
    config."""

    def __init__(
        self,
        native: Subject,
        date_time: datetime | str,
        aspects_to: Chart | None = None,
        config: Config = DEFAULTS,
    ) -> None:
        self._native = native
        self._date_time = date_time
        self._wrap_functions = {
            data.PROGRESSION_DATE_TIME: self.wrap_progression_date_time,
            data.PROGRESSED_DATE_TIME: self.wrap_progressed_date_time,
            data.PROGRESSION_METHOD: self.wrap_progression_method,
        }
        super().__init__(chart.PROGRESSED, aspects_to, config)

    def generate(self) -> None:
        self._progression_date_time = date.to_datetime(
            dt=self._date_time,
            lat=self._native.latitude,
            lon=self._native.longitude,
            offset=self._native.timezone_offset,
            time_zone=self._native.timezone,
        )
        progression_jd = date.to_jd(self._progression_date_time)
        progression_armc = ephemeris.get_angle(
            index=chart.ARMC,
            jd=progression_jd,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=chart.EQUAL,
        )
        self._progression_armc_longitude = progression_armc["lon"]
        self._progressed_jd, self._progressed_armc_longitude = forecast.progression(
            jd=self._native.julian_date,
            lat=self._native.latitude,
            lon=self._native.longitude,
            pjd=progression_jd,
            method=self._config.mc_progression_method,
        )
        self._obliquity = orbit.earth_obliquity(self._progressed_jd)
        self._triad[chart.SUN] = ephemeris.get_planet(chart.SUN, self._progressed_jd)
        self._triad[chart.MOON] = ephemeris.get_planet(chart.MOON, self._progressed_jd)
        if self._time_known:
            self._triad[chart.ASC] = ephemeris.armc_get_angle(
                index=chart.ASC,
                armc=self._progressed_armc_longitude,
                lat=self._native.latitude,
                obliquity=self._obliquity,
                house_system=self._config.house_system,
            )
            self._diurnal = condition.is_daytime_from(
                self._triad[chart.SUN], self._triad[chart.ASC]
            )
        self._moon_phase = condition.moon_phase_from(
            self._triad[chart.SUN], self._triad[chart.MOON]
        )
        self._objects = ephemeris.armc_get_objects(
            object_list=self._object_list,
            jd=self._progressed_jd,
            armc=self._progressed_armc_longitude,
            lat=self._native.latitude,
            lon=self._native.longitude,
            obliquity=self._obliquity,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        if self._time_known:
            self._houses = ephemeris.armc_get_houses(
                armc=self._progressed_armc_longitude,
                lat=self._native.latitude,
                obliquity=self._obliquity,
                house_system=self._config.house_system,
            )

    def wrap_progression_date_time(self) -> None:
        self.progression_date_time = wrap.DateTime(
            dt=self._progression_date_time,
            armc=self._progression_armc_longitude,
            config=self._config,
        )

    def wrap_progressed_date_time(self) -> None:
        self.progressed_date_time = wrap.DateTime(
            dt=self._progressed_jd,
            armc=self._progressed_armc_longitude,
            latitude=self._native.latitude,
            longitude=self._native.longitude,
            offset=self._native.timezone_offset,
            timezone=self._native.timezone,
            time_status=self._native.time_status,
            config=self._config,
        )

    def wrap_progression_method(self) -> None:
        self.progression_method = _(
            names.PROGRESSION_METHODS[self._config.mc_progression_method],
            self._config.locale,
        )


class Composite(Chart):
    """Generates a midpoint chart based on the two passed sets of data."""

    def __init__(
        self,
        native: Subject,
        partner: Subject,
        aspects_to: Chart | None = None,
        config: Config = DEFAULTS,
    ) -> None:
        self._native = native
        self._partner = partner
        self._wrap_functions = {
            data.PARTNER: self.wrap_partner,
        }
        super().__init__(chart.COMPOSITE, aspects_to, config)

    def generate(self) -> None:
        self._obliquity = midpoint.obliquity(
            self._native.julian_date, self._partner.julian_date
        )
        native_objects = ephemeris.get_objects(
            object_list=self._object_list,
            jd=self._native.julian_date,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        partner_objects = ephemeris.get_objects(
            object_list=self._object_list,
            jd=self._partner.julian_date,
            lat=self._partner.latitude,
            lon=self._partner.longitude,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        self._objects = midpoint.all(
            objects1=native_objects,
            objects2=partner_objects,
            obliquity=self._obliquity,
        )
        if self._time_known:
            if self._config.house_system == chart.WHOLE_SIGN:
                native_armc = ephemeris.get_angle(
                    index=chart.ARMC,
                    jd=self._native.julian_date,
                    lat=self._native.latitude,
                    lon=self._native.longitude,
                    house_system=self._config.house_system,
                )
                partner_armc = ephemeris.get_angle(
                    index=chart.ARMC,
                    jd=self._partner.julian_date,
                    lat=self._partner.latitude,
                    lon=self._partner.longitude,
                    house_system=self._config.house_system,
                )
                armc = midpoint.composite(native_armc, partner_armc, self._obliquity)[
                    "lon"
                ]
                latitude = (self._native.latitude + self._partner.latitude) / 2
                self._houses = ephemeris.armc_get_houses(
                    armc=armc,
                    lat=latitude,
                    obliquity=self._obliquity,
                    house_system=self._config.house_system,
                )
            else:
                native_houses = ephemeris.get_houses(
                    jd=self._native.julian_date,
                    lat=self._native.latitude,
                    lon=self._native.longitude,
                    house_system=self._config.house_system,
                )
                partner_houses = ephemeris.get_houses(
                    jd=self._partner.julian_date,
                    lat=self._partner.latitude,
                    lon=self._partner.longitude,
                    house_system=self._config.house_system,
                )
                self._houses = midpoint.all(
                    objects1=native_houses,
                    objects2=partner_houses,
                    obliquity=self._obliquity,
                )
            if chart.ASC in self._objects:
                self._triad[chart.ASC] = self._objects[chart.ASC]
            else:
                native_asc = ephemeris.get_angle(
                    index=chart.ASC,
                    jd=self._native.julian_date,
                    lat=self._native.latitude,
                    lon=self._native.longitude,
                    house_system=self._config.house_system,
                )
                partner_asc = ephemeris.get_angle(
                    index=chart.ASC,
                    jd=self._partner.julian_date,
                    lat=self._partner.latitude,
                    lon=self._partner.longitude,
                    house_system=self._config.house_system,
                )
                self._triad[chart.ASC] = midpoint.composite(
                    native_asc, partner_asc, self._obliquity
                )
        if chart.SUN in self._objects:
            self._triad[chart.SUN] = self._objects[chart.SUN]
        else:
            native_sun = ephemeris.get_planet(chart.SUN, self._native.julian_date)
            partner_sun = ephemeris.get_planet(chart.SUN, self._partner.julian_date)
            self._triad[chart.SUN] = midpoint.composite(
                native_sun, partner_sun, self._obliquity
            )
        if chart.MOON in self._objects:
            self._triad[chart.MOON] = self._objects[chart.MOON]
        else:
            native_moon = ephemeris.get_planet(chart.MOON, self._native.julian_date)
            partner_moon = ephemeris.get_planet(chart.MOON, self._partner.julian_date)
            self._triad[chart.MOON] = midpoint.composite(
                native_moon, partner_moon, self._obliquity
            )
        if self._time_known:
            self._diurnal = condition.is_daytime_from(
                self._triad[chart.SUN], self._triad[chart.ASC]
            )
        self._moon_phase = condition.moon_phase_from(
            self._triad[chart.SUN], self._triad[chart.MOON]
        )

    @property
    def _time_known(self) -> bool:
        return (
            self._native.time_status == chart.TIME_KNOWN
            and self._partner.time_status == chart.TIME_KNOWN
        )

    def wrap_partner(self):
        self.partner = wrap.Subject(self._partner, config=self._config)


class Transits(Chart):
    """Chart of the moment for the given coordinates. Structurally identical
    to the natal chart. Coordinates default to those specified in config."""

    def __init__(
        self,
        latitude: float | list | tuple | str | None = None,
        longitude: float | list | tuple | str | None = None,
        offset: float | None = None,
        timezone: str | None = None,
        aspects_to: Chart | None = None,
        houses_for_aspected: bool = False,
        config: Config = DEFAULTS,
    ) -> None:
        lat, lon = convert.coordinates(
            config.default_latitude if latitude is None else latitude,
            config.default_longitude if longitude is None else longitude,
        )
        date_time = date.localize(datetime.now(), lat, lon, offset, timezone)
        if (
            houses_for_aspected
            and aspects_to is not None
            and not aspects_to._time_known
        ):
            raise ValueError("Aspected chart has no houses without a known time.")
        self._native = Subject(date_time, lat, lon, offset, timezone)
        self._houses_for_aspected = houses_for_aspected
        super().__init__(chart.TRANSITS, aspects_to, config)

    def generate(self) -> None:
        self._obliquity = orbit.earth_obliquity(self._native.julian_date)
        self._triad[chart.SUN] = ephemeris.get_planet(
            chart.SUN, self._native.julian_date
        )
        self._triad[chart.MOON] = ephemeris.get_planet(
            chart.MOON, self._native.julian_date
        )
        self._triad[chart.ASC] = ephemeris.get_angle(
            index=chart.ASC,
            jd=self._native.julian_date,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=self._config.house_system,
        )
        self._diurnal = condition.is_daytime_from(
            self._triad[chart.SUN], self._triad[chart.ASC]
        )
        self._moon_phase = condition.moon_phase_from(
            self._triad[chart.SUN], self._triad[chart.MOON]
        )
        self._objects = ephemeris.get_objects(
            object_list=self._object_list,
            jd=self._native.julian_date,
            lat=self._native.latitude,
            lon=self._native.longitude,
            house_system=self._config.house_system,
            part_formula=self._config.part_formula,
        )
        self._houses = (
            ephemeris.get_houses(
                jd=self._native.julian_date,
                lat=self._native.latitude,
                lon=self._native.longitude,
                house_system=self._config.house_system,
            )
            if self._aspects_to is None or self._houses_for_aspected is False
            else self._aspects_to._houses
        )
