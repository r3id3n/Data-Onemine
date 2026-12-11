"""Construccion de rangos fecha/hora con la zona horaria de Chile."""
from datetime import date, datetime

import pytest

from mtdataonemine.services import estado_service, rssi_service, zanjas_unique_service
from mtdataonemine.utils import tz


def test_rssi_rango_verano_e_invierno():
    s, e = rssi_service.build_range_iso(date(2026, 1, 5), "08:00", date(2026, 7, 5), "20:30")
    assert s == "2026-01-05 08:00:00.000000 -03:00"
    assert e == "2026-07-05 20:30:00.000000 -04:00"


def test_rssi_acepta_datetime():
    s, _ = rssi_service.build_range_iso(datetime(2026, 1, 5, 23, 59), "08:00",
                                        date(2026, 1, 5), "09:00")
    assert s.startswith("2026-01-05 08:00")


@pytest.mark.parametrize("malo", ["8", "24:00", "08:60", "aa:bb", ""])
def test_rssi_hora_invalida(malo):
    with pytest.raises(ValueError, match="Hora inválida"):
        rssi_service._parse_hhmm(malo)


def test_estado_rangos():
    s, e = estado_service.build_range_offset(date(2026, 7, 1), "08:00", date(2026, 7, 1), "20:00")
    assert s.endswith("-04:00") and e.endswith("-04:00")
    n1, n2 = estado_service.build_range_naive_iso(date(2026, 7, 1), "08:00",
                                                  date(2026, 7, 2), "07:59")
    assert (n1, n2) == ("2026-07-01T08:00:00", "2026-07-02T07:59:00")


@pytest.mark.xfail(strict=True, reason="MEJORA: estado/zanjas no validan la hora como rssi; "
                                       "'8' da 'not enough values to unpack' en vez de un mensaje claro")
def test_estado_hora_invalida_mensaje_claro():
    with pytest.raises(ValueError, match="Hora inválida"):
        estado_service.build_range_offset(date(2026, 7, 1), "8", date(2026, 7, 1), "20:00")


def test_zanjas_rango():
    s, _ = zanjas_unique_service.build_range_iso(date(2026, 1, 1), "00:00",
                                                 date(2026, 1, 1), "23:59")
    assert s == "2026-01-01 00:00:00.000000 -03:00"


def test_tz_isoformat():
    dt = tz.parse_local_cl("2026-07-01", "13:45")
    assert tz.to_sql_datetimeoffset(dt) == "2026-07-01T13:45:00-04:00"


def test_offset_actual_formato():
    assert tz.current_cl_offset_str() in ("-03:00", "-04:00")
