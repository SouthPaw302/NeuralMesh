import unittest
from unittest.mock import patch
from neuralmesh import NeuralMeshClient

class ClientTest(unittest.TestCase):
    def test_contract(self):
        client = NeuralMeshClient("alpha", "example-token")
        with patch.object(client, "_request", return_value={"version": 1}) as request:
            client.submit("hello", request_id="01234567-0123-4123-8123-0123456789ab")
            self.assertEqual(request.call_args.kwargs["body"]["version"], 1)
            self.assertEqual(request.call_args.kwargs["body"]["mode"], "auto")
            client.poll("example", run_id=123, activity=True)
            self.assertEqual(request.call_args.args[0], {"version": 1, "id": "example", "runId": 123, "activity": 1})
    def test_insecure_endpoint(self):
        with self.assertRaises(ValueError):
            NeuralMeshClient("alpha", "token", "http://example.com")

if __name__ == "__main__":
    unittest.main()
