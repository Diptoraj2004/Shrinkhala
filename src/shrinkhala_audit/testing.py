"""In-memory stand-in for the Supabase client, for tests and offline demos.

It supports only the calls shrinkhala_audit makes. Like the real table, it assigns
an increasing `seq` on insert and refuses to be given one.
"""
from typing import Any


class _Response:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _Query:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.action = "select"
        self.filters: list[tuple[str, str, Any]] = []
        self.ordering: list[str] = []
        self.columns = "*"
        self.range_bounds: tuple[int, int] | None = None
        self.inserted: dict[str, Any] | None = None

    def insert(self, row: dict[str, Any]) -> "_Query":
        self.action, self.inserted = "insert", row
        return self

    def select(self, columns: str) -> "_Query":
        self.action = "select"
        self.columns = columns
        return self

    def eq(self, column: str, value: Any) -> "_Query":
        self.filters.append(("eq", column, value))
        return self

    def gt(self, column: str, value: Any) -> "_Query":
        self.filters.append(("gt", column, value))
        return self

    def order(self, column: str) -> "_Query":
        self.ordering.append(column)
        return self

    def range(self, start: int, end: int) -> "_Query":
        if start < 0 or end < start:
            raise ValueError("invalid range")
        self.range_bounds = (start, end)
        return self

    def execute(self) -> _Response:
        if self.action == "insert":
            assert self.inserted is not None
            if "seq" in self.inserted:
                raise ValueError("cannot insert a value into the generated column seq")
            row = {**self.inserted, "seq": len(self.rows) + 1}
            self.rows.append(row)
            return _Response([row])
        result = [
            row
            for row in self.rows
            if all(
                row.get(column) == value if op == "eq" else row.get(column) > value
                for op, column, value in self.filters
            )
        ]
        for column in reversed(self.ordering):
            result.sort(key=lambda row: row[column])
        if self.range_bounds is not None:
            start, end = self.range_bounds
            result = result[start : end + 1]
        if self.columns != "*":
            selected = [column.strip() for column in self.columns.split(",")]
            result = [{key: row.get(key) for key in selected} for row in result]
        return _Response(result)


class InMemorySupabase:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def table(self, name: str) -> _Query:
        assert name == "audit_trail"
        return _Query(self.rows)
