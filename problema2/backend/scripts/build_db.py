"""Build the local SQLite database the API reads.

Steps, each skipped when already done:
1. extract the SQL dump from the archive and load it,
2. add indexes,
3. build the aggregate tables the API queries, including the stock history.

Run from problema2/backend:  python -m scripts.build_db [--force]
"""

import argparse
import sqlite3
import tarfile
from pathlib import Path

from app.config import ARCHIVE_PATH, DATA_DIR, DB_PATH, DUMP_NAME
from scripts.stock_tables import build_stock_tables

INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_vanzari_bon ON vanzari(id_bon)",
    "CREATE INDEX IF NOT EXISTS ix_vanzari_produs ON vanzari(id_produs)",
    "CREATE INDEX IF NOT EXISTS ix_bonuri_magazin ON bonuri(id_magazin)",
    "CREATE INDEX IF NOT EXISTS ix_bonuri_client ON bonuri(id_client)",
)

# One row per product with its subcategory and main category.
PRODUCT_CATEGORY_VIEW = """
CREATE VIEW IF NOT EXISTS v_product_category AS
SELECT p.id AS product_id, p.nume AS product_name,
       sub.id AS subcategory_id, sub.nume AS subcategory,
       COALESCE(main.id, sub.id) AS category_id, COALESCE(main.nume, sub.nume) AS category
FROM produse p
JOIN categorii sub ON sub.id = p.id_categorie
LEFT JOIN categorii main ON main.id = sub.id_parinte
"""

# Aggregates are net of returns: returned lines carry negative quantity, value and profit.
AGGREGATES = {
    "agg_sales": """
        CREATE TABLE agg_sales AS
        SELECT b.id_magazin AS store_id, substr(b.cand, 1, 7) AS month, v.id_produs AS product_id,
               b.id_client IS NOT NULL AS has_card,
               SUM(v.cantitate) AS units, SUM(v.valoare_fara_tva) AS revenue, SUM(v.profit) AS profit
        FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
        GROUP BY 1, 2, 3, 4
    """,
    "agg_receipts": """
        CREATE TABLE agg_receipts AS
        SELECT id_magazin AS store_id, substr(cand, 1, 7) AS month, id_client IS NOT NULL AS has_card,
               COUNT(*) AS receipts
        FROM bonuri GROUP BY 1, 2, 3
    """,
    "agg_receipts_category": """
        CREATE TABLE agg_receipts_category AS
        SELECT b.id_magazin AS store_id, substr(b.cand, 1, 7) AS month, pc.category_id,
               COUNT(DISTINCT b.id) AS receipts
        FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
        JOIN v_product_category pc ON pc.product_id = v.id_produs
        GROUP BY 1, 2, 3
    """,
    "agg_customer_sales": """
        CREATE TABLE agg_customer_sales AS
        SELECT substr(b.cand, 1, 7) AS month, c.judet AS county, c.an_nasterii AS birth_year,
               pc.category_id, SUM(v.valoare_fara_tva) AS revenue, SUM(v.cantitate) AS units
        FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
        JOIN clienti c ON c.id = b.id_client
        JOIN v_product_category pc ON pc.product_id = v.id_produs
        GROUP BY 1, 2, 3, 4
    """,
    "agg_sales_daily": """
        CREATE TABLE agg_sales_daily AS
        SELECT b.id_magazin AS store_id, date(b.cand) AS day, pc.category_id,
               SUM(v.valoare_fara_tva) AS revenue
        FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
        JOIN v_product_category pc ON pc.product_id = v.id_produs
        GROUP BY 1, 2, 3
    """,
    # Daily sales of the products that were ever on a campaign, to compare campaigns with ordinary weeks.
    "agg_offer_products_daily": """
        CREATE TABLE agg_offer_products_daily AS
        SELECT b.id_magazin AS store_id, date(b.cand) AS day, v.id_produs AS product_id,
               SUM(v.cantitate) AS units, SUM(v.valoare_fara_tva) AS revenue, SUM(v.profit) AS profit
        FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
        WHERE v.id_produs IN (SELECT id_produs FROM oferte_produse)
        GROUP BY 1, 2, 3
    """,
    "agg_member_visits": """
        CREATE TABLE agg_member_visits AS
        SELECT id_client AS client_id, MAX(date(cand)) AS last_day, COUNT(*) AS visits
        FROM bonuri WHERE id_client IS NOT NULL GROUP BY 1
    """,
    # Receipt sizes count sale lines only (positive quantity); receipts holding only returns are left out.
    "agg_basket_receipts": """
        CREATE TABLE agg_basket_receipts AS
        SELECT b.id_magazin AS store_id, substr(b.cand, 1, 7) AS month,
               COUNT(*) AS receipts, SUM(r.lines = 1) AS single,
               SUM(r.value) AS value, SUM(CASE WHEN r.lines = 1 THEN r.value ELSE 0 END) AS single_value
        FROM (SELECT id_bon, COUNT(*) AS lines, SUM(valoare_fara_tva) AS value
              FROM vanzari WHERE cantitate > 0 GROUP BY id_bon) r
        JOIN bonuri b ON b.id = r.id_bon
        GROUP BY 1, 2
    """,
    "agg_basket_subcategory": """
        CREATE TABLE agg_basket_subcategory AS
        WITH lines AS (SELECT v.id_bon, pc.subcategory FROM vanzari v
                       JOIN v_product_category pc ON pc.product_id = v.id_produs WHERE v.cantitate > 0),
             sizes AS (SELECT id_bon, COUNT(*) AS lines FROM lines GROUP BY id_bon)
        SELECT b.id_magazin AS store_id, substr(b.cand, 1, 7) AS month, l.subcategory,
               COUNT(DISTINCT l.id_bon) AS receipts,
               COUNT(DISTINCT CASE WHEN s.lines = 1 THEN l.id_bon END) AS single_receipts
        FROM lines l JOIN sizes s ON s.id_bon = l.id_bon JOIN bonuri b ON b.id = l.id_bon
        GROUP BY 1, 2, 3
    """,
    # Pairs are counted on the whole network, per month, over receipts with two or more different products.
    "agg_basket_months": """
        CREATE TABLE agg_basket_months AS
        WITH items AS (SELECT DISTINCT id_bon, id_produs FROM vanzari WHERE cantitate > 0),
             multi AS (SELECT id_bon FROM items GROUP BY id_bon HAVING COUNT(*) >= 2),
             basket AS (SELECT i.id_bon, i.id_produs, substr(b.cand, 1, 7) AS month
                        FROM items i JOIN multi m ON m.id_bon = i.id_bon JOIN bonuri b ON b.id = i.id_bon)
        SELECT month, COUNT(DISTINCT id_bon) AS baskets FROM basket GROUP BY 1
    """,
    "agg_basket_products": """
        CREATE TABLE agg_basket_products AS
        WITH items AS (SELECT DISTINCT id_bon, id_produs FROM vanzari WHERE cantitate > 0),
             multi AS (SELECT id_bon FROM items GROUP BY id_bon HAVING COUNT(*) >= 2),
             basket AS (SELECT i.id_bon, i.id_produs, substr(b.cand, 1, 7) AS month
                        FROM items i JOIN multi m ON m.id_bon = i.id_bon JOIN bonuri b ON b.id = i.id_bon)
        SELECT month, id_produs AS product_id, COUNT(*) AS baskets FROM basket GROUP BY 1, 2
    """,
    "agg_basket_pairs": """
        CREATE TABLE agg_basket_pairs AS
        WITH items AS (SELECT DISTINCT id_bon, id_produs FROM vanzari WHERE cantitate > 0),
             multi AS (SELECT id_bon FROM items GROUP BY id_bon HAVING COUNT(*) >= 2),
             basket AS (SELECT i.id_bon, i.id_produs, substr(b.cand, 1, 7) AS month
                        FROM items i JOIN multi m ON m.id_bon = i.id_bon JOIN bonuri b ON b.id = i.id_bon)
        SELECT a.month, a.id_produs AS product_a, b.id_produs AS product_b, COUNT(*) AS together
        FROM basket a JOIN basket b ON a.id_bon = b.id_bon AND a.id_produs < b.id_produs
        GROUP BY 1, 2, 3
    """,
}

AGGREGATE_INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_agg_sales_store_month ON agg_sales(store_id, month)",
    "CREATE INDEX IF NOT EXISTS ix_agg_sales_product ON agg_sales(product_id)",
    "CREATE INDEX IF NOT EXISTS ix_agg_stock_month_store ON agg_stock_month(store_id, month)",
    "CREATE INDEX IF NOT EXISTS ix_agg_sales_daily_store ON agg_sales_daily(store_id)",
    "CREATE INDEX IF NOT EXISTS ix_agg_offer_products_daily ON agg_offer_products_daily(product_id, day)",
)


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()
    return row is not None


def extract_dump(archive: Path, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    dump_path = target_dir / DUMP_NAME
    if dump_path.exists():
        return dump_path
    with tarfile.open(archive) as tar:
        tar.extract(DUMP_NAME, path=target_dir, filter="data")
    return dump_path


def load_dump(conn: sqlite3.Connection, dump_path: Path) -> None:
    conn.executescript(dump_path.read_text(encoding="utf-8"))
    conn.commit()


def build_aggregates(conn: sqlite3.Connection) -> None:
    conn.execute(PRODUCT_CATEGORY_VIEW)
    for name, statement in AGGREGATES.items():
        if not table_exists(conn, name):
            conn.execute(statement)
    # Stock history is rebuilt day by day in Python, so it has its own builder.
    if not table_exists(conn, "agg_stock_month") or not table_exists(conn, "agg_stock_snapshot"):
        conn.execute("DROP TABLE IF EXISTS agg_stock_month")
        conn.execute("DROP TABLE IF EXISTS agg_stock_snapshot")
        build_stock_tables(conn)
    for statement in AGGREGATE_INDEXES:
        conn.execute(statement)
    conn.commit()


def ensure_database(db_path: Path = DB_PATH, force: bool = False) -> Path:
    """Create or complete the database and return its path."""
    if force and db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        if not table_exists(conn, "vanzari"):
            load_dump(conn, extract_dump(ARCHIVE_PATH, DATA_DIR))
        for statement in INDEXES:
            conn.execute(statement)
        build_aggregates(conn)
    finally:
        conn.close()
    return db_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="rebuild the database from the archive")
    args = parser.parse_args()
    print(f"Database ready at {ensure_database(force=args.force)}")


if __name__ == "__main__":
    main()
