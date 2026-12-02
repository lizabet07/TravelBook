from sqlalchemy import ColumnElement


def contains_text(column: ColumnElement[str], query: str) -> ColumnElement[bool]:
    escaped = query.replace("~", "~~").replace("%", "~%").replace("_", "~_").replace("[", "~[")
    return column.collate("Cyrillic_General_100_CI_AS").like(f"%{escaped}%", escape="~")
