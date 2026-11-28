"""Small synthetic source files for tests. Not real station data."""

from pathlib import Path

HEADER = ("SlNo,Station,Agency,State LGD Code,State,District LGD Code,District,Tehsil,Block,"
          "Village,River,Basin,Tributary,Subtributary,SubSubtributary,Local River,Latitude,"
          "Longitude,RL_MSL,Data Acquisition Time,Groundwater Level Telemetry 6 Hourly (meter)")


def row(number, station="Test Station", district="HYDERABAD", lat="17.30000000",
        lon="78.40000000", time="01-01-2026 00:00", value="-10.5", lgd="999"):
    return (f"{number},{station},Telangana GW,36,Telangana,{lgd},{district},-,-,-,-,-,-,-,-,-,"
            f"{lat},{lon},,{time},{value}")


def write_csv(path: Path, rows: list[str], header: str = HEADER, encoding: str = "utf-8") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join([header, *rows]) + "\r\n").encode(encoding))
    return path
