from __future__ import annotations

import pytest
from sqlalchemy import Engine

from arcanus import Criteria, Cursor, Page
from arcanus.criteria import Ordering
from arcanus.materia.sqlalchemy import Session
from tests.transmuters import Author


class TestCursorPagination:
    @pytest.mark.parametrize(
        "key", ("-field", "+field", "-id", "+id", "-name", "+name")
    )
    def test_cursor_round_trip_by_literal_and_scalar_fields(
        self, engine: Engine, key: str
    ):
        with Session(engine) as session:
            session.add_all(
                [
                    Author(name="Literal Cursor A", field="Physics"),
                    Author(name="Literal Cursor B", field="History"),
                    Author(name="Literal Cursor C", field="Physics"),
                ]
            )
            session.flush()
            filters = (Author["name"].starts_with("Literal Cursor "),)
            orders = Ordering[Author].model_validate([key]).orders
            expected = session.list(Author, expressions=filters, order_bys=orders)
            page = session.list(Author, expressions=filters, order_bys=orders, limit=1)
            ids = []
            for _ in range(3):
                (item,) = page
                ids.append(item.id)
                cursor = Cursor[Author].from_expressions(
                    order_bys=orders,
                    bookmark=Cursor[Author].bookmark_from_item(item, orders),
                    limit=1,
                )
                decoded = Cursor[Author](str(cursor))
                assert tuple(decoded.order_by) == (
                    (key,) if key[1:] == "id" else (key, "-id")
                )
                orders = decoded.order_by.orders
                bookmark = decoded.bookmark.expression
                assert bookmark is not None
                page = session.list(
                    Author,
                    expressions=(*filters, bookmark),
                    order_bys=orders,
                    limit=decoded.limit,
                )

            assert not page
            assert ids == [author.id for author in expected]
            assert len(set(ids)) == 3

    @pytest.mark.parametrize(
        "operator", ("contains", "not_contains", "starts_with", "ends_with")
    )
    @pytest.mark.parametrize(
        ("pattern", "escape", "autoescape"),
        (
            ("100%_", None, False),
            ("100/%/_", "/", False),
            ("100%_", None, True),
            ("100%_", "^", True),
        ),
    )
    def test_substring_cursor_preserves_matches(
        self,
        engine: Engine,
        operator: str,
        pattern: str,
        escape: str | None,
        autoescape: bool,
    ):
        with Session(engine) as session:
            session.add_all(
                Author(name=name, field="Physics")
                for name in ("100%_", "100XY", "other")
            )
            session.flush()
            expression = Author["name"].operate(
                operator, pattern, escape=escape, autoescape=autoescape
            )
            expected = session.list(Author, expressions=(expression,))
            cursor = Cursor[Author].from_expressions(
                expressions=(expression,), order_bys=(Author["id"].asc(),)
            )
            decoded = Cursor[Author](str(cursor))
            assert decoded.criteria is not None
            actual = session.list(Author, expressions=decoded.criteria.expressions)
            assert [author.name for author in actual] == [
                author.name for author in expected
            ]
            restored = decoded.criteria.expressions[0]
            assert restored.escape == escape
            assert restored.autoescape == autoescape

    @pytest.mark.parametrize("operator", ("like", "ilike", "not_like"))
    def test_escaped_like_cursor_preserves_matches(self, engine: Engine, operator: str):
        with Session(engine) as session:
            session.add_all(
                Author(name=name, field="Physics")
                for name in ("100%_", "100XY", "other")
            )
            session.flush()
            expression = Author["name"].operate(operator, "100/%/_", escape="/")
            expected = session.list(Author, expressions=(expression,))
            cursor = Cursor[Author].from_expressions(
                expressions=(expression,), order_bys=(Author["id"].asc(),)
            )
            decoded = Cursor[Author](str(cursor))
            assert decoded.criteria is not None
            actual = session.list(Author, expressions=decoded.criteria.expressions)
            assert [author.name for author in actual] == [
                author.name for author in expected
            ]

    def test_cursor_pagination_with_expressions_orders_and_count(self, engine: Engine):
        criteria = Criteria[Author].model_validate(
            {
                "name": {"starts_with": "Cursor Manual Page"},
                "field": {"eq": "Science Fiction"},
            }
        )
        limit = 2
        orders = (Author["id"].asc(),)

        with Session(engine) as session:
            authors = [
                Author(name="Cursor Manual Page A", field="Science Fiction"),
                Author(name="Cursor Manual Page B", field="Science Fiction"),
                Author(name="Cursor Manual Page C", field="Science Fiction"),
                Author(name="Cursor Manual Page D", field="Science Fiction"),
                Author(name="Cursor Manual Page Outside", field="History"),
            ]
            session.add_all(authors)
            session.flush()
            for author in authors:
                author.revalidate()

            total = session.count(Author, expressions=criteria.expressions)
            first_items = session.list(
                Author,
                limit=limit + 1,
                order_bys=orders,
                expressions=criteria.expressions,
            )
            first_page_items = tuple(first_items[:limit])
            first_bookmark = Cursor[Author].bookmark_from_item(
                first_page_items[-1], orders
            )
            first_cursor = Cursor[Author].from_expressions(
                expressions=criteria.expressions,
                bookmark=first_bookmark,
                order_bys=orders,
                limit=limit,
            )
            first_page = Page(
                items=first_page_items,
                total=total,
                next_cursor=str(first_cursor),
                has_more=len(first_items) > limit,
            )

            decoded = Cursor[Author](first_page.next_cursor)
            assert decoded.criteria is not None
            bookmark_expression = decoded.bookmark.expression
            second_items = session.list(
                Author,
                limit=decoded.limit + 1 if decoded.limit is not None else None,
                order_bys=decoded.order_by.orders,
                expressions=(
                    *decoded.criteria.expressions,
                    *(
                        (bookmark_expression,)
                        if bookmark_expression is not None
                        else ()
                    ),
                ),
            )
            second_page_items = tuple(second_items[: decoded.limit])
            second_bookmark = (
                Cursor[Author].bookmark_from_item(
                    second_page_items[-1], decoded.order_by.orders
                )
                if second_page_items
                else decoded.bookmark.expression
            )
            second_cursor = Cursor[Author].from_expressions(
                expressions=decoded.criteria.expressions,
                bookmark=second_bookmark,
                order_bys=decoded.order_by.orders,
                limit=decoded.limit,
            )
            second_page = Page(
                items=second_page_items,
                total=total,
                next_cursor=str(second_cursor),
                has_more=len(second_items) > limit,
            )

            assert total == 4
            assert first_page.has_more is True
            assert [author.name for author in first_page] == [
                "Cursor Manual Page A",
                "Cursor Manual Page B",
            ]
            assert decoded.order_by == ("+id",)
            # Ascending keys cover the trailing NULLS LAST region too.
            assert decoded.bookmark.model_dump(
                mode="json", by_alias=True, exclude_none=True
            ) == {
                "or": [
                    {"id": {"gt": authors[1].id}},
                    {"id": {"is_null": True}},
                ]
            }
            assert second_page.has_more is False
            assert second_page.next_cursor is not None
            assert [author.name for author in second_page] == [
                "Cursor Manual Page C",
                "Cursor Manual Page D",
            ]

    def test_cursor_pagination_with_descending_user_order(self, engine: Engine):
        criteria = Criteria[Author].model_validate(
            {"name": {"starts_with": "Descending Manual Cursor"}}
        )
        limit = 2
        orders = (Author["name"].desc(),)

        with Session(engine) as session:
            authors = [
                Author(name="Descending Manual Cursor A", field="Physics"),
                Author(name="Descending Manual Cursor B", field="Physics"),
                Author(name="Descending Manual Cursor C", field="Physics"),
                Author(name="Descending Manual Cursor D", field="Physics"),
            ]
            session.add_all(authors)
            session.flush()
            for author in authors:
                author.revalidate()

            first_items = session.list(
                Author,
                limit=limit + 1,
                order_bys=orders,
                expressions=criteria.expressions,
            )
            first_page_items = tuple(first_items[:limit])
            bookmark = Cursor[Author].bookmark_from_item(first_page_items[-1], orders)
            cursor = Cursor[Author].from_expressions(
                expressions=criteria.expressions,
                bookmark=bookmark,
                order_bys=orders,
                limit=limit,
            )
            decoded = Cursor[Author](str(cursor))
            assert decoded.criteria is not None
            bookmark_expression = decoded.bookmark.expression

            second_items = session.list(
                Author,
                limit=decoded.limit + 1 if decoded.limit is not None else None,
                order_bys=decoded.order_by.orders,
                expressions=(
                    *decoded.criteria.expressions,
                    *(
                        (bookmark_expression,)
                        if bookmark_expression is not None
                        else ()
                    ),
                ),
            )
            second_page_items = tuple(second_items[: decoded.limit])
            second_bookmark = (
                Cursor[Author].bookmark_from_item(
                    second_page_items[-1], decoded.order_by.orders
                )
                if second_page_items
                else decoded.bookmark.expression
            )
            second_cursor = Cursor[Author].from_expressions(
                expressions=decoded.criteria.expressions,
                bookmark=second_bookmark,
                order_bys=decoded.order_by.orders,
                limit=decoded.limit,
            )
            second_page = Page(
                items=second_page_items,
                total=4,
                next_cursor=str(second_cursor),
                has_more=len(second_items) > limit,
            )

            assert [author.name for author in first_page_items] == [
                "Descending Manual Cursor D",
                "Descending Manual Cursor C",
            ]
            assert decoded.order_by == ("-name", "-id")
            assert decoded.bookmark.model_dump(
                mode="json", by_alias=True, exclude_none=True
            ) == {
                "or": [
                    {"name": {"lt": "Descending Manual Cursor C"}},
                    {
                        "and": [
                            {"name": {"eq": "Descending Manual Cursor C"}},
                            {"id": {"lt": authors[2].id}},
                        ]
                    },
                ]
            }
            assert second_page.has_more is False
            assert second_page.next_cursor is not None
            assert [author.name for author in second_page] == [
                "Descending Manual Cursor B",
                "Descending Manual Cursor A",
            ]

    def test_cursor_pagination_with_empty_result_has_empty_bookmark(
        self, engine: Engine
    ):
        criteria = Criteria[Author].model_validate(
            {"name": {"starts_with": "Empty Manual Cursor"}}
        )
        limit = 2
        orders = (Author["id"].desc(),)

        with Session(engine) as session:
            total = session.count(Author, expressions=criteria.expressions)
            first_items = session.list(
                Author,
                limit=limit + 1,
                order_bys=orders,
                expressions=criteria.expressions,
            )
            first_page_items = tuple(first_items[:limit])
            bookmark = (
                Cursor[Author].bookmark_from_item(first_page_items[-1], orders)
                if first_page_items
                else None
            )
            cursor = Cursor[Author].from_expressions(
                expressions=criteria.expressions,
                bookmark=bookmark,
                order_bys=orders,
                limit=limit,
            )
            page = Page(
                items=first_page_items,
                total=total,
                next_cursor=str(cursor),
                has_more=len(first_items) > limit,
            )

            decoded = Cursor[Author](page.next_cursor)

            assert page.items == ()
            assert page.total == 0
            assert page.has_more is False
            assert decoded.bookmark.expression is None
            assert (
                decoded.bookmark.model_dump(
                    mode="json", by_alias=True, exclude_none=True
                )
                == {}
            )
