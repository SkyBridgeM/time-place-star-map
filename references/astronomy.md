# Observation and time

Use `event.date` (YYYY-MM-DD), `event.time` (HH:MM or HH:MM:SS) and `event.place`. The clock is local to the observation site. Supply both `latitude` and `longitude` in decimal degrees or omit both for a place search. Positive values mean north and east. A manual `timezone` such as `Europe/London` overrides the coordinate lookup.

When a local hour occurs twice, ask which UTC offset applies. Set `event.fold` to 0 for the earlier instant or 1 for the later instant, or use the matching quoted `event.utc_offset` such as "+01:00". A skipped time needs a corrected observation. Do not silently shift it.

The zenith is at the centre, north up and east left. The projection uses Skyfield, JPL ephemerides and the Hipparcos catalogue down to magnitude 6.5. Stars geometrically above the horizon are included even in daylight. Weather, terrain and light pollution are outside the model. Accuracy of historical civil time depends on available time zone data.

The first run caches star, ephemeris and constellation data. Automatic ephemeris selection covers years 1550–2650 subject to the data file's exact bounds. Dates outside the smaller DE440s range need a larger download. See [sources and licence terms](../THIRD_PARTY_NOTICES.md).
