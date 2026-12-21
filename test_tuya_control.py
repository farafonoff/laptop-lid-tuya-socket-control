import logging, tempfile, unittest
from pathlib import Path
from unittest import mock
import tuya_control as tc

CFG = {"device_id": "d", "ip": "1.2.3.4", "local_key": "k"}

def ctl(cloud=True):
    d = tempfile.mkdtemp()
    if cloud:
        (Path(d) / "tinytuya.json").write_text('{"apiKey":"a","apiSecret":"s","apiRegion":"eu"}')
    return tc.SocketController(CFG, Path(d))

def dev(result=None, exc=None):
    m = mock.MagicMock()
    if exc: m.set_status.side_effect = exc
    else: m.set_status.return_value = result
    return m

class T(unittest.TestCase):
    def test_local_ok_no_cloud(self):
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev({"dps": {"1": True}})), \
             mock.patch.object(tc.tinytuya, "Cloud") as cl:
            c = ctl(); self.assertTrue(c.apply(True)); cl.assert_not_called(); self.assertTrue(c.applied)
    def test_local_fails_cloud_ok(self):
        cloud = mock.MagicMock(token="t"); cloud.sendcommand.return_value = {"success": True}
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev(exc=OSError("down"))), \
             mock.patch.object(tc.tinytuya, "Cloud", return_value=cloud):
            c = ctl(); self.assertTrue(c.apply(False))
            cloud.sendcommand.assert_called_once_with("d", {"commands": [{"code": "switch_1", "value": False}]})
            self.assertIs(c.applied, False)
    def test_local_error_dict_falls_back(self):
        cloud = mock.MagicMock(token="t"); cloud.sendcommand.return_value = {"success": True}
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev({"Error": "Network Error", "Err": "901"})), \
             mock.patch.object(tc.tinytuya, "Cloud", return_value=cloud):
            self.assertTrue(ctl().apply(True))
    def test_both_fail_not_applied(self):
        cloud = mock.MagicMock(token="t"); cloud.sendcommand.return_value = {"success": False, "msg": "x"}
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev(exc=OSError())), \
             mock.patch.object(tc.tinytuya, "Cloud", return_value=cloud):
            c = ctl(); self.assertFalse(c.apply(True)); self.assertIsNone(c.applied)
    def test_no_cloud_config(self):
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev(exc=OSError())):
            self.assertFalse(ctl(cloud=False).apply(True))
    def test_cloud_login_failure(self):
        with mock.patch.object(tc.tinytuya, "OutletDevice", return_value=dev(exc=OSError())), \
             mock.patch.object(tc.tinytuya, "Cloud", return_value=mock.MagicMock(token=None, error="bad")):
            self.assertFalse(ctl().apply(True))
if __name__ == "__main__":
    unittest.main()
