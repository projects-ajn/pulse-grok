import json
import logging

from pulse.log import JsonFormatter


def test_extra_fields_become_json_keys() -> None:
    record = logging.makeLogRecord({"name": "pulse.ingest", "levelname": "WARNING",
                                    "msg": "fetch_failed", "city": "montreal", "layer": "http_503"})
    line = json.loads(JsonFormatter().format(record))
    assert line["event"] == "fetch_failed"
    assert line["city"] == "montreal"
    assert "args" not in line
