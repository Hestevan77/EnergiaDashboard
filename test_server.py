import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import server


class ImportNewCpeTest(unittest.TestCase):
    def test_accepts_a_new_cpe_for_a_new_invoice(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "energy_bills.json"
            source.write_text(json.dumps({"invoices": [{"folder_month": "2025-12", "cpe": "PT-OLD"}]}))
            extracted = {
                "classification": "electricity_invoice",
                "supplier": "Utility",
                "document_number": "DOC-2",
                "invoice_number": "INV-2",
                "cpe": "PT-NEW",
                "billing_period": {"start": "2026-01-01", "end": "2026-01-31"},
                "validation": {"status": "validated"},
            }
            with patch.object(server, "SOURCE", source), \
                 patch.object(server, "rclone_list", side_effect=[["Janeiro"], ["new.pdf"]]), \
                 patch.object(server.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=b"%PDF", stderr=b"")), \
                 patch.object(server, "extract_invoice", return_value=extracted):
                status, result = server.update_month()

            self.assertEqual(status, 200)
            self.assertEqual(result["status"], "success")
            saved = json.loads(source.read_text())
            self.assertEqual(saved["invoices"][-1]["cpe"], "PT-NEW")

    def test_imports_multiple_invoices_from_distinct_suppliers(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "energy_bills.json"
            source.write_text(json.dumps({"invoices": [{"folder_month": "2025-12", "cpe": "PT-OLD"}]}))
            invoices = [
                {"classification": "electricity_invoice", "supplier": "Repsol", "document_number": "DOC-2", "invoice_number": "INV-2", "cpe": "PT-NEW", "billing_period": {"start": "2026-01-01", "end": "2026-01-12"}, "validation": {"status": "validated"}},
                {"classification": "electricity_invoice", "supplier": "EDP", "document_number": "DOC-3", "invoice_number": "INV-3", "cpe": "PT-NEW", "billing_period": {"start": "2026-01-13", "end": "2026-01-31"}, "validation": {"status": "validated"}},
            ]
            with patch.object(server, "SOURCE", source), \
                 patch.object(server, "rclone_list", side_effect=[["Janeiro"], ["repsol.pdf", "edp.pdf"]]), \
                 patch.object(server.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=b"%PDF", stderr=b"")), \
                 patch.object(server, "extract_invoice", side_effect=invoices):
                status, result = server.update_month()

            self.assertEqual(status, 200)
            self.assertEqual(result["status"], "success")
            saved = json.loads(source.read_text())
            self.assertEqual([x["supplier"] for x in saved["invoices"][-2:]], ["Repsol", "EDP"])
            self.assertEqual(saved["monthly_processing"]["2026-01"]["electricity_invoices"], 2)

    def test_blocks_multiple_invoices_from_same_supplier_without_writing(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "energy_bills.json"
            original = {"invoices": [{"folder_month": "2025-12", "cpe": "PT-OLD"}]}
            source.write_text(json.dumps(original))
            invoices = [
                {"classification": "electricity_invoice", "supplier": "Repsol", "document_number": "DOC-2", "invoice_number": "INV-2", "cpe": "PT-NEW", "billing_period": {"start": "2026-01-01", "end": "2026-01-12"}, "validation": {"status": "validated"}},
                {"classification": "electricity_invoice", "supplier": " repsol ", "document_number": "DOC-3", "invoice_number": "INV-3", "cpe": "PT-NEW", "billing_period": {"start": "2026-01-13", "end": "2026-01-31"}, "validation": {"status": "validated"}},
            ]
            with patch.object(server, "SOURCE", source), \
                 patch.object(server, "rclone_list", side_effect=[["Janeiro"], ["a.pdf", "b.pdf"]]), \
                 patch.object(server.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=b"%PDF", stderr=b"")), \
                 patch.object(server, "extract_invoice", side_effect=invoices):
                status, result = server.update_month()

            self.assertEqual(status, 500)
            self.assertIn("mesmo fornecedor", result["message"])
            self.assertEqual(json.loads(source.read_text()), original)


if __name__ == "__main__":
    unittest.main()
