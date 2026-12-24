"""`4M Store.exe --self-test`: proves the packaged app works, using a temporary folder.

It never touches the shop's data. The result goes to self-test.txt in the
current folder, because the installed app has no console.
"""

from __future__ import annotations

import os
import tempfile
import traceback
from pathlib import Path


def run() -> int:
    report, code = [], 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["M4_DATA_DIR"] = folder
        try:
            import database as db
            import paths
            from invoice import generate_invoice
            from main import App

            db.init_db()
            pid = db.add_product(name="سويت شيرت", description="", category="Sweater", fabric="Cotton", size="L",
                                 price=500, quantity=4, image_path="")
            sale_id = db.record_sale([dict(product_id=pid, unit_price=500.0, quantity=3)])
            sale, items = db.get_sale(sale_id)
            pdf = generate_invoice(sale_id, [dict(i) for i in items], sale["total"])
            assert db.get_product(pid)["quantity"] == 1, "stock is wrong after a sale"
            assert sale["total"] == 1500, "the sale total is wrong"
            assert Path(pdf).stat().st_size > 5000, "the invoice is empty"
            assert db.check_database() == [], "the database check failed"
            report.append("database and invoice: ok")

            app = App()
            for key in ("sales", "inventory", "history"):
                app.show(key)
                app.update()
            app.destroy()
            report.append("all screens open: ok")
            report.append(f"packaged: {paths.FROZEN}")
        except Exception:
            code = 1
            report.append(traceback.format_exc())
    report.append("RESULT: " + ("FAILED" if code else "PASSED"))
    Path("self-test.txt").write_text("\n".join(report), encoding="utf-8")
    return code
