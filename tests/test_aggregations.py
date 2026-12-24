"""Tests for aggregation functions."""

import pytest

from minidb_sql import (
    Column,
    ColumnNotFoundError,
    ColumnType,
    InvalidQueryError,
    MiniDB,
    SyntaxError_,
    TypeMismatchError,
)


class TestAggregations:
    """Tests for aggregation functions."""

    @pytest.fixture
    def db(self):
        """Create a populated test database."""
        db = MiniDB()
        db.create_table(
            'sales',
            [
                Column('id', ColumnType.INTEGER, primary_key=True),
                Column('product', ColumnType.STRING),
                Column('category', ColumnType.STRING),
                Column('quantity', ColumnType.INTEGER),
                Column('price', ColumnType.FLOAT),
            ],
        )

        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (1, 'Widget', 'A', 10, 9.99)")
        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (2, 'Gadget', 'A', 5, 19.99)")
        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (3, 'Gizmo', 'B', 20, 4.99)")
        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (4, 'Widget', 'B', 15, 9.99)")
        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (5, 'Gadget', 'A', 8, 19.99)")
        db.execute("INSERT INTO sales (id, product, category, quantity, price) VALUES (6, 'Gizmo', 'B', 12, 4.99)")

        return db

    def test_count_all(self, db):
        """Test COUNT(*) function."""
        results = db.query('SELECT COUNT(*) FROM sales')

        assert len(results) == 1
        assert results[0]['COUNT(*)'] == 6

    def test_count_column(self, db):
        """Test COUNT(column) function."""
        results = db.query('SELECT COUNT(product) FROM sales')

        assert len(results) == 1
        assert results[0]['COUNT(product)'] == 6

    def test_sum(self, db):
        """Test SUM function."""
        results = db.query('SELECT SUM(quantity) FROM sales')

        assert len(results) == 1
        assert results[0]['SUM(quantity)'] == 70  # 10+5+20+15+8+12

    def test_sum_of_strings_is_a_type_error(self):
        """SUM on text must not raise a raw TypeError."""
        db = MiniDB()
        db.execute('CREATE TABLE names (id INTEGER PRIMARY KEY, name STRING)')
        db.execute("INSERT INTO names (id, name) VALUES (1, 'a')")
        db.execute("INSERT INTO names (id, name) VALUES (2, 'b')")
        with pytest.raises(TypeMismatchError):
            db.query('SELECT SUM(name) FROM names')

    def test_sum_of_boolean_raises(self):
        """SUM and AVG must not add True as 1. COUNT still counts."""
        db = MiniDB()
        db.execute('CREATE TABLE flags (id INTEGER PRIMARY KEY, flag BOOLEAN)')
        assert db.query('SELECT SUM(flag) FROM flags') == [{'SUM(flag)': None}]
        assert db.query('SELECT AVG(flag) FROM flags') == [{'AVG(flag)': None}]
        assert db.query('SELECT COUNT(flag) FROM flags') == [{'COUNT(flag)': 0}]

        db.execute('INSERT INTO flags (id, flag) VALUES (1, NULL)')
        assert db.query('SELECT SUM(flag) FROM flags') == [{'SUM(flag)': None}]
        assert db.query('SELECT AVG(flag) FROM flags') == [{'AVG(flag)': None}]

        db.execute('INSERT INTO flags (id, flag) VALUES (2, TRUE)')
        db.execute('INSERT INTO flags (id, flag) VALUES (3, TRUE)')
        db.execute('INSERT INTO flags (id, flag) VALUES (4, FALSE)')
        with pytest.raises(TypeMismatchError):
            db.query('SELECT SUM(flag) FROM flags')
        with pytest.raises(TypeMismatchError):
            db.query('SELECT AVG(flag) FROM flags')
        with pytest.raises(TypeMismatchError):
            db.query('SELECT flag, SUM(flag) FROM flags GROUP BY flag')
        assert db.query('SELECT COUNT(flag) FROM flags') == [{'COUNT(flag)': 3}]
        assert db.query('SELECT MIN(flag) FROM flags') == [{'MIN(flag)': False}]
        assert db.query('SELECT MAX(flag) FROM flags') == [{'MAX(flag)': True}]

    def test_select_star_group_by_rejects_hidden_columns(self, db):
        """SELECT * GROUP BY must not drop columns that were not grouped."""
        with pytest.raises(InvalidQueryError):
            db.query('SELECT * FROM sales GROUP BY category')

    def test_avg(self, db):
        """Test AVG function."""
        results = db.query('SELECT AVG(price) FROM sales')

        assert len(results) == 1
        expected_avg = (9.99 + 19.99 + 4.99 + 9.99 + 19.99 + 4.99) / 6
        assert abs(results[0]['AVG(price)'] - expected_avg) < 0.01

    def test_min(self, db):
        """Test MIN function."""
        results = db.query('SELECT MIN(price) FROM sales')

        assert len(results) == 1
        assert results[0]['MIN(price)'] == 4.99

    def test_max(self, db):
        """Test MAX function."""
        results = db.query('SELECT MAX(quantity) FROM sales')

        assert len(results) == 1
        assert results[0]['MAX(quantity)'] == 20

    def test_group_by_count(self, db):
        """Test GROUP BY with COUNT."""
        results = db.query('SELECT category, COUNT(*) FROM sales GROUP BY category')

        assert len(results) == 2
        cat_counts = {r['category']: r['COUNT(*)'] for r in results}
        assert cat_counts['A'] == 3
        assert cat_counts['B'] == 3

    def test_group_by_sum(self, db):
        """Test GROUP BY with SUM."""
        results = db.query('SELECT category, SUM(quantity) FROM sales GROUP BY category')

        assert len(results) == 2
        cat_sums = {r['category']: r['SUM(quantity)'] for r in results}
        assert cat_sums['A'] == 23  # 10+5+8
        assert cat_sums['B'] == 47  # 20+15+12

    def test_group_by_avg(self, db):
        """Test GROUP BY with AVG."""
        results = db.query('SELECT category, AVG(price) FROM sales GROUP BY category')

        assert len(results) == 2
        cat_avgs = {r['category']: r['AVG(price)'] for r in results}
        # Category A: (9.99 + 19.99 + 19.99) / 3 = 16.66
        # Category B: (4.99 + 9.99 + 4.99) / 3 = 6.66
        assert abs(cat_avgs['A'] - 16.66) < 0.01
        assert abs(cat_avgs['B'] - 6.66) < 0.01

    def test_group_by_multiple_aggregates(self, db):
        """Test GROUP BY with multiple aggregate functions."""
        results = db.query("""
            SELECT category, COUNT(*), SUM(quantity), MIN(price), MAX(price)
            FROM sales GROUP BY category
        """)

        assert len(results) == 2

        for r in results:
            if r['category'] == 'A':
                assert r['COUNT(*)'] == 3
                assert r['SUM(quantity)'] == 23
                assert r['MIN(price)'] == 9.99
                assert r['MAX(price)'] == 19.99
            else:
                assert r['category'] == 'B'
                assert r['COUNT(*)'] == 3
                assert r['SUM(quantity)'] == 47
                assert r['MIN(price)'] == 4.99
                assert r['MAX(price)'] == 9.99

    def test_group_by_with_where(self, db):
        """Test GROUP BY combined with WHERE."""
        results = db.query("""
            SELECT category, SUM(quantity)
            FROM sales
            WHERE quantity > 10
            GROUP BY category
        """)

        # Only category 'B' has rows with quantity > 10
        # id=3: quantity=20 (B), id=4: quantity=15 (B), id=6: quantity=12 (B)
        assert len(results) == 1
        assert results[0]['category'] == 'B'
        assert results[0]['SUM(quantity)'] == 47  # 20+15+12

    def test_aggregate_with_where(self, db):
        """Test aggregate function with WHERE clause."""
        results = db.query("SELECT SUM(quantity) FROM sales WHERE category = 'A'")

        assert len(results) == 1
        assert results[0]['SUM(quantity)'] == 23  # 10+5+8

    def test_group_by_unknown_column(self, db):
        """GROUP BY a missing column raises ColumnNotFoundError."""
        with pytest.raises(ColumnNotFoundError):
            db.query('SELECT COUNT(*) FROM sales GROUP BY missing')

    def test_sum_unknown_column(self, db):
        """SUM of a missing column raises ColumnNotFoundError."""
        with pytest.raises(ColumnNotFoundError):
            db.query('SELECT SUM(missing) FROM sales')

    def test_sum_unknown_column_empty_table(self):
        """SUM of a missing column raises even when the table has no rows."""
        db = MiniDB()
        db.execute('CREATE TABLE empty (id INTEGER PRIMARY KEY)')
        with pytest.raises(ColumnNotFoundError):
            db.query('SELECT SUM(missing) FROM empty')

    def test_group_by_having_count_not_in_select(self, db):
        """HAVING COUNT(*) works even when COUNT(*) is not a SELECT column."""
        results = db.query('SELECT category FROM sales GROUP BY category HAVING COUNT(*) > 2')

        names = {r['category'] for r in results}
        assert names == {'A', 'B'}
        assert all('COUNT(*)' not in r for r in results)

        empty = db.query('SELECT category FROM sales GROUP BY category HAVING COUNT(*) > 3')
        assert empty == []

    def test_group_by_having_count(self, db):
        """HAVING COUNT(*) > 2 keeps both categories (A and B each have 3)."""
        results = db.query('SELECT category, COUNT(*) FROM sales GROUP BY category HAVING COUNT(*) > 2')

        assert len(results) == 2
        cat_counts = {r['category']: r['COUNT(*)'] for r in results}
        assert cat_counts['A'] == 3
        assert cat_counts['B'] == 3

    def test_group_by_having_sum(self, db):
        """HAVING SUM(quantity) > 30 keeps only category B (sum 47)."""
        results = db.query('SELECT category, SUM(quantity) FROM sales GROUP BY category HAVING SUM(quantity) > 30')

        assert len(results) == 1
        assert results[0]['category'] == 'B'
        assert results[0]['SUM(quantity)'] == 47

    def test_having_qualified_sum(self):
        """HAVING SUM(orders.quantity) reads the grouped aggregate label."""
        db = MiniDB()
        db.execute('CREATE TABLE orders (id INTEGER, quantity INTEGER)')
        db.execute('INSERT INTO orders (id, quantity) VALUES (1, 3)')
        db.execute('INSERT INTO orders (id, quantity) VALUES (1, 4)')

        kept = db.query('SELECT id, SUM(orders.quantity) FROM orders GROUP BY id HAVING SUM(orders.quantity) > 1')
        assert kept == [{'id': 1, 'SUM(orders.quantity)': 7}]

        dropped = db.query('SELECT id, SUM(orders.quantity) FROM orders GROUP BY id HAVING SUM(orders.quantity) > 100')
        assert dropped == []

        bare = db.query('SELECT id, SUM(quantity) FROM orders GROUP BY id HAVING SUM(quantity) > 1')
        assert bare == [{'id': 1, 'SUM(quantity)': 7}]

    def test_group_by_having_alias(self, db):
        """HAVING can filter on a SELECT aggregate alias."""
        results = db.query('SELECT category, COUNT(*) AS n FROM sales GROUP BY category HAVING n > 2')

        assert len(results) == 2
        cat_counts = {r['category']: r['n'] for r in results}
        assert cat_counts['A'] == 3
        assert cat_counts['B'] == 3

    def test_group_by_column_alias_is_the_output_key(self):
        """SELECT dept AS department keeps department, not dept."""
        db = MiniDB()
        db.execute('CREATE TABLE g (id INTEGER PRIMARY KEY, dept STRING)')
        db.execute("INSERT INTO g (id, dept) VALUES (1, 'a')")
        db.execute("INSERT INTO g (id, dept) VALUES (2, 'a')")
        results = db.query('SELECT dept AS department, COUNT(*) AS n FROM g GROUP BY dept')
        assert results == [{'department': 'a', 'n': 2}]
        filtered = db.query("SELECT dept AS department, COUNT(*) AS n FROM g GROUP BY dept HAVING dept = 'a'")
        assert filtered == [{'department': 'a', 'n': 2}]
        assert db.query("SELECT dept AS department FROM g GROUP BY dept HAVING dept = 'z'") == []
        by_source = db.query('SELECT dept AS department, COUNT(*) AS n FROM g GROUP BY dept ORDER BY dept')
        assert by_source == [{'department': 'a', 'n': 2}]
        by_alias = db.query('SELECT dept AS department, COUNT(*) AS n FROM g GROUP BY dept ORDER BY department')
        assert by_alias == [{'department': 'a', 'n': 2}]

    def test_having_after_where(self, db):
        """HAVING filters groups after WHERE has already dropped rows."""
        results = db.query("""
            SELECT category, COUNT(*)
            FROM sales
            WHERE quantity >= 10
            GROUP BY category
            HAVING COUNT(*) > 1
        """)

        assert len(results) == 1
        assert results[0]['category'] == 'B'
        assert results[0]['COUNT(*)'] == 3

    def test_having_ungrouped_aggregate(self, db):
        """HAVING applies to the single ungrouped aggregate row."""
        kept = db.query('SELECT COUNT(*) FROM sales HAVING COUNT(*) > 1')
        assert len(kept) == 1
        assert kept[0]['COUNT(*)'] == 6

        dropped = db.query('SELECT COUNT(*) FROM sales HAVING COUNT(*) > 10')
        assert dropped == []

    def test_bare_column_with_aggregate_requires_group_by(self, db):
        """SELECT category, COUNT(*) without GROUP BY is not a one-row count."""
        with pytest.raises(InvalidQueryError):
            db.query('SELECT category, COUNT(*) FROM sales')

    def test_having_without_group_by_or_aggregates(self, db):
        """HAVING without GROUP BY or SELECT aggregates raises InvalidQueryError."""
        with pytest.raises(InvalidQueryError):
            db.query('SELECT * FROM sales HAVING COUNT(*) > 1')
        with pytest.raises(InvalidQueryError):
            db.query("SELECT category FROM sales HAVING category = 'A'")

    def test_group_by_name_having_count(self):
        """GROUP BY name HAVING COUNT(*) > 1 keeps the duplicated name."""
        db = MiniDB()
        db.create_table(
            'users',
            [
                Column('id', ColumnType.INTEGER, primary_key=True),
                Column('name', ColumnType.STRING),
            ],
        )
        db.execute("INSERT INTO users (id, name) VALUES (1, 'Alice')")
        db.execute("INSERT INTO users (id, name) VALUES (2, 'Alice')")
        db.execute("INSERT INTO users (id, name) VALUES (3, 'Bob')")

        results = db.query('SELECT name, COUNT(*) FROM users GROUP BY name HAVING COUNT(*) > 1')

        assert len(results) == 1
        assert results[0]['name'] == 'Alice'
        assert results[0]['COUNT(*)'] == 2

    def test_order_by_sum_of_joined_column(self):
        """ORDER BY SUM(orders.total) sorts the grouped totals."""
        db = MiniDB()
        db.execute('CREATE TABLE users (id INTEGER PRIMARY KEY, name STRING)')
        db.execute('CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total FLOAT)')
        db.execute("INSERT INTO users (id, name) VALUES (1, 'Alice')")
        db.execute("INSERT INTO users (id, name) VALUES (2, 'Bob')")
        db.execute('INSERT INTO orders (id, user_id, total) VALUES (1, 1, 10.0)')
        db.execute('INSERT INTO orders (id, user_id, total) VALUES (2, 2, 30.0)')
        db.execute('INSERT INTO orders (id, user_id, total) VALUES (3, 1, 5.0)')

        rows = db.query("""
            SELECT users.name, SUM(orders.total)
            FROM users
            JOIN orders ON users.id = orders.user_id
            GROUP BY users.name
            ORDER BY SUM(orders.total) DESC
        """)

        assert [row['name'] for row in rows] == ['Bob', 'Alice']
        assert rows[0]['SUM(orders.total)'] == 30.0
        assert rows[1]['SUM(orders.total)'] == 15.0

    def test_order_by_aliased_count_ignores_unmatched_join(self):
        """ORDER BY the aggregate expression still works when SELECT aliases it.

        A LEFT JOIN customer with no orders counts as 0, not 1.
        """
        db = MiniDB()
        db.execute('CREATE TABLE customers (id INTEGER PRIMARY KEY, name STRING)')
        db.execute('CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER)')
        db.execute("INSERT INTO customers (id, name) VALUES (1, 'Ada')")
        db.execute("INSERT INTO customers (id, name) VALUES (2, 'Bea')")
        db.execute('INSERT INTO orders (id, customer_id) VALUES (1, 1)')
        db.execute('INSERT INTO orders (id, customer_id) VALUES (2, 1)')

        rows = db.query("""
            SELECT customers.name, COUNT(orders.id) AS n
            FROM customers
            LEFT JOIN orders ON customers.id = orders.customer_id
            GROUP BY customers.name
            ORDER BY COUNT(orders.id) DESC
        """)

        assert rows == [{'name': 'Ada', 'n': 2}, {'name': 'Bea', 'n': 0}]

    def test_count_distinct_ignores_repeat_names_and_null(self):
        """COUNT(DISTINCT name) counts each non-NULL name once."""
        db = MiniDB()
        db.execute('CREATE TABLE kids (id INTEGER PRIMARY KEY, name STRING, room INTEGER)')
        db.execute("INSERT INTO kids (id, name, room) VALUES (1, 'Noa', 1)")
        db.execute("INSERT INTO kids (id, name, room) VALUES (2, 'Noa', 2)")
        db.execute("INSERT INTO kids (id, name, room) VALUES (3, 'Max', 1)")
        db.execute('INSERT INTO kids (id, name, room) VALUES (4, NULL, 1)')

        assert db.query('SELECT COUNT(DISTINCT name) FROM kids') == [{'COUNT(DISTINCT name)': 2}]
        rows = db.query('SELECT room, COUNT(DISTINCT name) AS names FROM kids GROUP BY room ORDER BY room')
        assert rows == [{'room': 1, 'names': 2}, {'room': 2, 'names': 1}]
        with pytest.raises(SyntaxError_):
            db.query('SELECT COUNT(DISTINCT *) FROM kids')

    def test_column_named_count_or_max_is_not_a_function_call(self):
        """A column may be named count or max. The call still needs parentheses."""
        db = MiniDB()
        db.execute('CREATE TABLE t (count INTEGER, max INTEGER)')
        db.execute('INSERT INTO t (count, max) VALUES (7, 4)')
        assert db.query('SELECT count FROM t') == [{'count': 7}]
        assert db.query('SELECT max FROM t') == [{'max': 4}]
        assert db.query('SELECT t.count FROM t') == [{'count': 7}]
        assert db.query('SELECT count FROM t WHERE count = 7') == [{'count': 7}]
        assert db.query('SELECT COUNT(count) FROM t') == [{'COUNT(count)': 1}]
        assert db.query('SELECT SUM(count) FROM t') == [{'SUM(count)': 7}]
        assert db.query('SELECT MAX(max) FROM t') == [{'MAX(max)': 4}]
        assert db.query('SELECT COUNT(*) FROM t') == [{'COUNT(*)': 1}]
