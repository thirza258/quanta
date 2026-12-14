"""Run with `python3 -m unittest` from this directory. Needs no model."""

import unittest

import markdown_layout as m

LESSON = """## Start with a simple picture

A comparison is useful. See [the guide](https://example.com/guide) first.

- **Price to earnings ($P/E$)**: divides *equity* value.
1. Second item

| Measure | Formula |
| --- | --- |
| Debt | $\\$10.0\\text{M}$ |

$$
EV = E + D
$$

```python
print("keep me")
```"""


class LayoutTest(unittest.TestCase):
    def test_round_trip_is_exact(self):
        layout = m.markdown_layout(LESSON)
        self.assertEqual(m.assemble(layout, {}), LESSON)

    def test_pieces_hold_no_markdown_structure(self):
        pieces = m.pieces(m.markdown_layout(LESSON))
        self.assertIn("Start with a simple picture", pieces)
        self.assertIn("A comparison is useful. See {mdlink0} first.", pieces)
        self.assertIn("Measure", pieces)
        self.assertIn("Second item", pieces)
        for piece in pieces:
            self.assertNotIn("\n", piece)
            self.assertNotIn("print(", piece)
            self.assertNotIn("EV = E", piece)
        # A cell holding only a formula is not sent to the model.
        self.assertNotIn("$\\$10.0\\text{M}$", pieces)

    def test_assemble_restores_links(self):
        layout = m.markdown_layout("Read [this](https://x.test) now.")
        self.assertEqual(
            m.assemble(layout, {"Read {mdlink0} now.": "Lea {mdlink0} ahora."}),
            "Lea [this](https://x.test) ahora.",
        )

    def test_acceptable_rejects_damage(self):
        source = "The **gap** is $\\$5$ and {mdlink0}."
        self.assertTrue(m.acceptable(source, "La **brecha** es $\\$5$ y {mdlink0}."))
        self.assertFalse(m.acceptable(source, "La ** brecha es $$5$ y {mdlink0}."))
        self.assertFalse(m.acceptable(source, "La **brecha** es $\\$5$."))
        self.assertFalse(m.acceptable("Rate", "* * * * * * * *"))
        self.assertFalse(m.acceptable("Rate", "ZXQHBQAZXQ"))

    def test_tidy_emphasis(self):
        self.assertEqual(
            m.tidy_emphasis("является ** ошибка**: стоимость*капитала* и $a * b$", True),
            "является **ошибка**: стоимость *капитала* и $a * b$",
        )
        self.assertEqual(m.tidy_emphasis("これは** 重要 **です", False), "これは**重要**です")

    def test_without_emphasis_keeps_math(self):
        self.assertEqual(m.without_emphasis("**Bold** and $a*b$"), "Bold and $a*b$")

    def test_trim_trailing_stops(self):
        self.assertEqual(
            m.trim_trailing_stops("Jaccard $1/3=0.333$.", "雅克卡尔 $1/3=0.333$. . . . . . ."),
            "雅克卡尔 $1/3=0.333$.",
        )
        self.assertEqual(m.trim_trailing_stops("Wait...", "Espera..."), "Espera...")
        self.assertEqual(m.trim_trailing_stops("Done", "完成。。。。"), "完成")

    def test_clean_translation(self):
        self.assertEqual(
            m.clean_translation("Costs $99. Then it compounds.", "成本 $99. . . . . . 然后复合。"),
            "成本 $99. 然后复合。",
        )
        self.assertEqual(
            m.clean_translation("Use $0.06$.", "使用 $0.06$) (中文(简体) )."),
            "使用 $0.06$).",
        )
        self.assertEqual(m.clean_translation("+USD 900,000", "+ USD 900.000"), "+USD 900.000")
        self.assertEqual(m.clean_translation("Mean pooling", "# Mean pooling #"), "Mean pooling")
        self.assertEqual(m.clean_translation("C# basics", "Dasar C#"), "Dasar C#")

    def test_tidy_spacing(self):
        self.assertEqual(m.tidy_spacing("です。 次に", False), "です。次に")
        self.assertEqual(m.tidy_spacing("Done. Next", True), "Done. Next")


if __name__ == "__main__":
    unittest.main()
