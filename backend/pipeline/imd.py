"""IMD Pune yearly 0.25 degree daily gridded rainfall (binary), served by a web form.

Layout published by IMD: one float32 record per day of 129 latitudes (6.5 to
38.5 north) by 135 longitudes (66.5 to 100.0 east); no data is -999.
"""

import calendar

from .archive import Resource

URL = "https://imdpune.gov.in/cmpg/Griddata/rainfall.php"
LATITUDES, LONGITUDES, BYTES_PER_VALUE = 129, 135, 4
LICENCE = ("No formal licence published; IMD asks users to cite Pai et al. (2014) "
           "and disclaims liability")


def expected_bytes(year: int) -> int:
    return (366 if calendar.isleap(year) else 365) * LATITUDES * LONGITUDES * BYTES_PER_VALUE


def resource(year: int) -> Resource:
    return Resource("imd-gridded-rainfall-0p25", f"imd-rf25-{year}", URL,
                    f"IMD 0.25 degree daily rainfall {year}", "grd",
                    published_size=expected_bytes(year), licence=LICENCE,
                    form={"rain": str(year)})
