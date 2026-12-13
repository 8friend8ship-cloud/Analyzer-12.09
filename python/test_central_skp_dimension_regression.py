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

if __name__=="__main__": unittest.main()
