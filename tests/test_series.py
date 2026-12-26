import os
import sqlite3
import struct
from types import SimpleNamespace

import pytest

from oscar_mcp.database import OscarDatabase
from oscar_mcp.series import decode, night


def test_sparse_gain_and_clipping():
    row = dict(
        count=2,
        compression_method=0,
        data_blob=struct.pack("<hh", 70, 80),
        time_blob=struct.pack("<II", 0, 1000),
        first_time=100,
        gain=0.1,
        offset=0,
    )
    assert decode(row, 100, 1100) == [[100, 7]]
    row.update(time_blob=None, event_type=0, rate=200)
    assert decode(row, 300, 500) == [[300, 8]]
    with pytest.raises(ValueError):
        decode(dict(row, compression_method=1), 0, 2000)


def test_flow_limit():
    with pytest.raises(ValueError):
        night(None, 1, "2024-01-01", ["FlowRate"])


@pytest.mark.skipif(os.name != "posix", reason="POSIX snapshot")
def test_snapshot_is_read_only(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    connect = sqlite3.connect
    con = connect(path)
    con.execute("CREATE TABLE example(x)")
    con.close()

    def restricted(url, **kwargs):
        if "immutable" not in url:
            error = sqlite3.OperationalError("read-only environment")
            error.sqlite_errorcode = sqlite3.SQLITE_CANTOPEN
            raise error
        return connect(url, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", restricted)
    db = OscarDatabase(SimpleNamespace(db_path=path))
    assert db.query("SELECT * FROM example") == []
    with pytest.raises(sqlite3.OperationalError):
        db.connection.execute("DELETE FROM example")
    (tmp_path / "test.db-wal").touch()
    with pytest.raises(RuntimeError, match="Close OSCAR"):
        db.query("SELECT * FROM example")
