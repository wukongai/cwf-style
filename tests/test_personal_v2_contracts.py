import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from shared.personal_v2_contract import (
    PersonalContractError,
    freeze_sha256,
    parse_strict_json,
    validate_personal_library_index,
    validate_personal_profile,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE_EXAMPLE = ROOT / "examples" / "personal-profile-synthetic.json"
INDEX_EXAMPLE = ROOT / "examples" / "personal-style-library-index-synthetic.json"


class PersonalV2ContractTests(unittest.TestCase):
    def load_profile(self):
        return parse_strict_json(PROFILE_EXAMPLE.read_text(encoding="utf-8"))

    def load_index(self):
        return parse_strict_json(INDEX_EXAMPLE.read_text(encoding="utf-8"))

    def test_confirmed_personal_profile_and_proposed_isolation(self):
        profile = self.load_profile()
        res = validate_personal_profile(profile)
        self.assertEqual(res["status"], "personal_profile_checked")
        self.assertTrue(res["ready_for_prepare"])
        self.assertEqual(res["dna_coverage"]["boundaries_and_taboos"], "insufficient_evidence")
        self.assertEqual(res["utility_claim"], False)

        draft = copy.deepcopy(profile)
        draft["status"] = "proposed"
        draft["confirmed_by_user"] = False
        draft["confirmation_ref"] = None
        draft_res = validate_personal_profile(draft)
        self.assertFalse(draft_res["ready_for_prepare"])

        bad = copy.deepcopy(profile)
        bad["confirmation_ref"] = None
        with self.assertRaises(PersonalContractError):
            validate_personal_profile(bad)

    def test_six_dna_dimensions_and_anti_ai_and_contrast_enforced(self):
        profile = self.load_profile()
        missing_dna = copy.deepcopy(profile)
        del missing_dna["language_dna"]["rhetoric"]
        with self.assertRaises(PersonalContractError):
            validate_personal_profile(missing_dna)

        quota_bad = copy.deepcopy(profile)
        quota_bad["language_dna"]["syntax_and_rhythm"]["quantitative_observations"]["usage_policy"] = "hard_quota"
        with self.assertRaises(PersonalContractError):
            validate_personal_profile(quota_bad)

        ai_bad = copy.deepcopy(profile)
        ai_bad["transfer_policy"]["anti_ai_contamination"]["eligible_authorship"] = ["ai_light_edit"]
        with self.assertRaises(PersonalContractError):
            validate_personal_profile(ai_bad)

        contrast_bad = copy.deepcopy(profile)
        contrast_bad["expression"]["synthetic_examples"][0]["text"] = "只有普通示例没有三档对照"
        with self.assertRaises(PersonalContractError):
            validate_personal_profile(contrast_bad)

    def test_library_index_disk_verification_and_escape_guard(self):
        profile = self.load_profile()
        index = self.load_index()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target_dir = root / "00 索引与档案"
            target_dir.mkdir(parents=True)
            (target_dir / "synthetic-creator-ai-longform-v1.profile.json").write_text(
                json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (target_dir / "synthetic-creator-ai-longform-v1.expression.json").write_text(
                json.dumps(profile["expression"], ensure_ascii=False, indent=2), encoding="utf-8"
            )
            index["entries"][0]["content_sha256"] = freeze_sha256(profile)
            index["entries"][0]["expression_sha256"] = freeze_sha256(profile["expression"])
            res = validate_personal_library_index(index, library_root=root)
            self.assertTrue(res["files_verified"])
            self.assertEqual(res["callable_count"], 1)

            escape = copy.deepcopy(index)
            escape["entries"][0]["profile_path"] = "../outside.json"
            with self.assertRaises(PersonalContractError):
                validate_personal_library_index(escape, library_root=root)

    def test_cli_validate_personal_profile_and_library(self):
        p1 = subprocess.run(
            [sys.executable, "-B", "-m", "shared.cli", "distill", "validate-personal", "--profile", str(PROFILE_EXAMPLE)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p1.returncode, 0, p1.stderr)
        out1 = json.loads(p1.stdout)
        self.assertEqual(out1["status"], "personal_profile_checked")

        p2 = subprocess.run(
            [sys.executable, "-B", "-m", "shared.cli", "library", "validate-personal", "--index", str(INDEX_EXAMPLE)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p2.returncode, 0, p2.stderr)
        out2 = json.loads(p2.stdout)
        self.assertEqual(out2["status"], "library_index_checked")


if __name__ == "__main__":
    unittest.main()
