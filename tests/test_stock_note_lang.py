"""The out-of-stock note on /registry/items names the store; with no store name it fell back to English "The store"
on the Hebrew page too (2026-12-21)."""
from test_mine_find import _ready


def test_stock_note_without_a_store_name_is_in_the_page_language(client, app_module):
    """A gift with no store name and an out-of-stock report said "The store" on the Hebrew page."""
    _ready(client, app_module, 1)
    with app_module.app.app_context():
        db = app_module.get_db()
        item = db.execute("SELECT * FROM registry_items").fetchone()
        db.execute("UPDATE registry_items SET store='' WHERE id=?", (item["id"],))
        db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (item["catalog_id"],))
        db.commit()
    he = client.get("/registry/items?lang=he").get_data(as_text=True)
    en = client.get("/registry/items?lang=en").get_data(as_text=True)
    assert "stock-news" in en and "stock-news" in he
    assert "The store" not in he and "לפי החנות" in he
    assert "The store lists this as out of stock" in en
