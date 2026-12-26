import unittest
from decimal import Decimal as D
from verify_sword_slash import CASE, check, check_tab, rage_review, read, timing


class SlashTests(unittest.TestCase):
    def test_panels(self):
        result = check()
        tabs = result["tabs"]
        self.assertEqual([tabs[k]["dps"] for k in ("strike", "shockwave", "blood_wave", "sand_disc")],
                         ["5178.98", None, "6729.52", "1482.88"])
        self.assertEqual([k for k,v in tabs.items() if not v["hit_exact_to_cent"]], ["blood_wave"])
        self.assertFalse(result["rage"]["independent_uncapped_critical"])
        self.assertEqual(result["rage"]["normal_candidate"], 10)
        self.assertEqual(result["rage"]["stacking_candidate"], 40)

    def test_single_enemy_observation_complete(self):
        rage = check()["rage"]
        self.assertEqual(rage["observation_status"], "completed")
        self.assertEqual((rage["delta"], rage["cap"]), (40, 63))
        self.assertTrue(rage["consistent"])
        self.assertFalse(rage["independent_uncapped_critical"])

    def test_reject_corrupt_data(self):
        for key, value in (("average_hit", D("2235.80")), ("dps", D("6730")), ("aps", D("3.02"))):
            case = read(CASE)
            tab = case["tabs"]["blood_wave"]
            tab[key] = value
            with self.assertRaises(ValueError):
                check_tab("blood_wave", tab, case["crit_pct"], case["crit_bonus_pct"])
        case = read(CASE)
        tab = case["tabs"]["strike"]
        tab["hands"][0]["physical"][0] += 1
        with self.assertRaises(ValueError):
            check_tab("strike", tab, case["crit_pct"], case["crit_bonus_pct"])

    def test_capped_hit_is_not_evidence_of_full_gain(self):
        case = read(CASE)
        case["rage_reference"].update(readings=[35, 63], critical_confirmed=True, isolated_hit_confirmed=True)
        self.assertFalse(rage_review(case)["independent_uncapped_critical"])

    def test_transition_separate_from_steady_rate(self):
        sample = dict(event="attack_start", fps=60, starts=[0,20,40,73,88,103], switch_index=3)
        result = timing(sample)
        self.assertEqual((result["before_median_frames"], result["crossing_frames"],
                          result["first_after_frames"], result["after_aps"]), (20,33,15,4))
        with self.assertRaises(ValueError):
            timing(dict(sample, event="disc_contact"))
        with self.assertRaises(ValueError):
            timing(dict(sample, starts=[0,20,40,40,60,80]))


if __name__ == "__main__":
    unittest.main()
