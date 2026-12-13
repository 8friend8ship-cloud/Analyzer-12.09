import unittest
from central_skp_seed_builder import component_seed_rows
from central_skp_vff_geometry_crosscheck import IDENTITY_13, _transform, _matmul

class Regression(unittest.TestCase):
    def test_identity(self):
        p=(1.25,2.5,7.75)
        self.assertEqual(_transform(p,IDENTITY_13),p)
        m=[2,0,0,0,3,0,0,0,4,5,6,7,1]
        self.assertEqual(_matmul(IDENTITY_13,m),m)
        self.assertEqual(_matmul(m,IDENTITY_13),m)
        self.assertEqual(_transform(p,m),(7.5,13.5,38.0))
    def test_counts(self):
        for comp,expected,status in [
            ({"used_instance_count":0,"instance_count":99},0,"NATIVE_USED_COUNT"),
            ({"used_instance_count":4,"traversal_effective_occurrence_count":4},4,"NATIVE_USED_COUNT"),
            ({"used_instance_count":4,"traversal_effective_occurrence_count":3},None,"HOLD_COUNT_MISMATCH"),
            ({"used_instance_count":True},None,"HOLD_INVALID_NATIVE_COUNT"),
            ({"used_instance_count":-1},None,"HOLD_INVALID_NATIVE_COUNT"),
            ({"instance_count":1},None,"LEGACY_COUNT_NOT_VERIFIED"),
        ]:
            with self.subTest(comp=comp):
                row=component_seed_rows("model",{"components":[{"definition_name":"x",**comp}]})[0]
                e=row["feature_json"]["dimension_evidence"]
                self.assertEqual(e["quantity_used"],expected)
                self.assertEqual(e["count_status"],status)
                self.assertFalse(e["standalone_furniture_quantity_verified"])
                self.assertNotIn("quantity=None",row["seed_text"])
                self.assertEqual(e["world_occurrence_bounds"],[])

class WorldBinding(unittest.TestCase):
    def test_world_provenance_and_worker_contract(self):
        import pathlib, tempfile
        from unittest.mock import patch
        from central_skp_seed_builder import bind_world_dimensions, file_sha256
        b={"min":[0,0,0],"max":[10,20,30],"width":10,"depth":20,"height":30}
        with tempfile.TemporaryDirectory() as tmp:
            source=pathlib.Path(tmp)/"fixture.skp"
            source.write_bytes(b"fixture")
            h=file_sha256(source)
            m={"model":{"path":str(source),"file_size":7,"bounds_mm":b},"qa":{"geometry_crosscheck":{"pass":True}},"components":[{"definition_name":"x","persistent_id":7,"used_instance_count":1}]}
            e={"missing_definition_refs":{},"recursive_guard_hits":0,"world_bounds_mm":b,"world_occurrences":[{"name":"x","definition_id":7,"path":[0],"bounds_mm":b}],"effective_instance_total":1,"canonical_sha256":"fixture"}
            def bundle(): return {"seeds":component_seed_rows("model",m)}
            with patch("central_skp_vff_geometry_crosscheck.parse_skp",return_value=e):
                result=bind_world_dimensions(bundle(),m,source,h)
                self.assertEqual(result["world_dimension_qa"]["component_occurrences"],1)
                self.assertEqual(result["world_dimension_qa"]["collision_qa"],"PENDING")
                self.assertEqual(result["seeds"][0]["feature_json"]["dimension_evidence"]["world_occurrence_bounds"],e["world_occurrences"])
                with self.assertRaisesRegex(ValueError,"HOLD_SOURCE_IDENTITY"):
                    bind_world_dimensions(bundle(),m,source,"0"*64)
                m["components"][0]["persistent_id"]=8
                with self.assertRaisesRegex(ValueError,"HOLD_COMPONENT_IDENTITY_OR_COUNT"):
                    bind_world_dimensions(bundle(),m,source,h)
        worker=(pathlib.Path(__file__).resolve().parents[1]/"scripts/central_sketchup_nightly_worker.ps1").read_text(encoding="utf-8-sig")
        for token in ("$attemptId=[Guid]::NewGuid()", "SOURCE_CHANGED_DURING_EXPORT", "--source-skp $item.path --source-sha256 $sourceSha", "SEED_BUILDER_EXIT_FAIL", "SEED_BUILDER_WORLD_QA_FAIL", "input_hash=$sourceSha;inventory_key=$item.key"):
            self.assertIn(token,worker)

class PendingGate(unittest.TestCase):
    def test_pending_worker_never_publishes_or_completes(self):
        from pathlib import Path
        worker=(Path(__file__).resolve().parents[1]/"scripts/central_sketchup_nightly_worker.ps1").read_text(encoding="utf-8-sig")
        tail=worker.split("# Native geometry is only a staging result",1)[1]
        for token in ("final_qa_pass=$false", "drive_readback_x2=$false", "consumer_ack=$false", "central_seed_promoted=0", "local_qa_pending_receipt.json", "[IO.FileMode]::CreateNew"):
            self.assertIn(token,tail)
        for token in ("final_qa_pass=$true", "Copy-Item", "Add-Content -Path $DoneFile", "$ReceiptStage"):
            self.assertNotIn(token,tail)

if __name__=="__main__": unittest.main()
