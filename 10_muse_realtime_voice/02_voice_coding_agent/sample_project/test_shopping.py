# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

import unittest

from shopping import subtotal, total

BASKET = [("apples", 0.50, 4), ("bread", 2.00, 1), ("coffee", 6.00, 2)]


class TestShopping(unittest.TestCase):
    def test_subtotal_counts_quantities(self):
        self.assertEqual(subtotal(BASKET), 16.00)

    def test_total_without_a_code(self):
        self.assertEqual(total(BASKET), 16.00)

    def test_discount_code(self):
        self.assertEqual(total(BASKET, "SAVE10"), 14.40)

    def test_unknown_code_is_ignored(self):
        self.assertEqual(total(BASKET, "NOPE"), 16.00)


if __name__ == "__main__":
    unittest.main()
