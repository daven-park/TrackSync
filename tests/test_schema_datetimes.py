"""Response schemas label every datetime as UTC (specs/011 R8): a field added later cannot go out naive."""

import datetime
import inspect
import typing

import pytest
from pydantic import BaseModel

from setlister.api import schemas

pytestmark = pytest.mark.unit

RESPONSE_MODELS = [
    model
    for _, model in inspect.getmembers(schemas, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == schemas.__name__
]


def test_every_datetime_field_in_response_schemas_uses_utc_datetime():
    utc_markers = list(typing.get_args(schemas.UtcDateTime)[1:])
    naive = [
        f"{model.__name__}.{name}"
        for model in RESPONSE_MODELS
        for name, field in model.model_fields.items()
        if datetime.datetime in (field.annotation, *typing.get_args(field.annotation))
        and field.metadata != utc_markers
    ]

    assert RESPONSE_MODELS  # the scan found the schemas
    assert naive == []
