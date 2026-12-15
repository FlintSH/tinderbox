import re
import unittest
from pathlib import Path

from check_body import validate

root = Path(__file__).resolve().parents[1]
ui, backend, docs = re.findall(r"````markdown\n(.*?)\n````", (root / "references/examples.md").read_text(), re.S)


# Only URL shape is checked. No requests are sent.
sample = ui
ui = ui.replace("example.org", "github.com/user-attachments/assets")


class CheckBody(unittest.TestCase):
    def test_examples(self):
        for body in (ui, backend, docs):
            self.assertEqual(validate(body, ui=body == ui), [])

    def test_incomplete(self):
        self.assertTrue(validate((root / "assets/body.md").read_text()))
        for body in (docs.replace("**What**", "**How**"), docs.replace("## Demo", "## Proof"),
                     docs.split("## Verification")[0], docs.replace("- [x]", "-"),
                     backend.replace("**Active link**", "Active link"), ui.replace("</details>", ""),
                     backend.replace("## Demo", "## Demo\n\n" + "word " * 151),
                     re.sub(r"## Demo.*?## Verification", "## Demo\n\n## Verification", docs, flags=re.S)):
            self.assertTrue(validate(body))

    def test_ui_proof(self):
        self.assertTrue(validate(sample, ui=True))
        self.assertTrue(validate(ui.replace("github.com", "127.0.0.1"), ui=True))
        self.assertTrue(validate(backend, ui=True))
        self.assertTrue(validate(ui.replace("https://", "file:///"), ui=True))
        self.assertTrue(validate(docs + "\n[clip](https://example.org/demo)", ui=True))

    def test_folded_steps(self):
        self.assertEqual(validate(ui.replace("1. Disconnect", "1. " + "step " * 180)), [])


if __name__ == "__main__":
    unittest.main()
