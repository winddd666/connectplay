from __future__ import annotations

import json
import unittest

try:
    import httpx2

    from connectplay.game import Position
    from connectplay.web import _shutdown_search_executor, _stream_search_payloads, app
except ImportError:
    httpx2 = None  # type: ignore[assignment]
    app = None


def tearDownModule() -> None:
    if app is not None:
        _shutdown_search_executor()


@unittest.skipIf(httpx2 is None, "web dependencies are not installed")
class WebApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        assert httpx2 is not None
        self.client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            base_url="http://test",
        )
        self.record = {"rules": {"version": "rules-v1", "k": 3}, "moves": []}

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    async def test_health(self) -> None:
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "rulesVersion": "rules-v1"})

    async def test_move_sequence_and_winning_run(self) -> None:
        record = self.record
        for point in ([0, 0], [10, 10], [1, 0], [11, 10], [2, 0]):
            response = await self.client.post(
                "/api/move", json={"record": record, "point": point}
            )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            record = payload["record"]

        self.assertEqual(payload["winner"], "black")
        self.assertEqual(payload["winningRun"], [[0, 0], [1, 0], [2, 0]])

    async def test_rejects_duplicate_move(self) -> None:
        self.record["moves"] = [[0, 0]]
        response = await self.client.post(
            "/api/move", json={"record": self.record, "point": [0, 0]}
        )
        self.assertEqual(response.status_code, 409)

    async def test_rejects_unknown_fields(self) -> None:
        record = {**self.record, "unexpected": True}
        response = await self.client.post("/api/position", json=record)
        self.assertEqual(response.status_code, 422)

    async def test_analysis_is_labeled_as_heuristic(self) -> None:
        response = await self.client.post("/api/analyze", json=self.record)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["source"], "heuristic-v1")
        self.assertEqual(payload["candidates"][0]["point"], [0, 0])

    async def test_single_worker_search_contract(self) -> None:
        response = await self.client.post(
            "/api/search",
            json={
                "record": self.record,
                "simulations": 64,
                "workers": 1,
                "seed": 12,
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["source"], "mcts-root-parallel-v1")
        self.assertEqual(payload["rulesVersion"], "rules-v1")
        self.assertEqual(payload["simulations"], 64)
        self.assertEqual(payload["workers"], 1)
        self.assertEqual(payload["candidates"][0]["point"], [0, 0])
        self.assertEqual(payload["candidates"][0]["visits"], 64)

    async def test_two_worker_search_contract(self) -> None:
        record = {"rules": {"version": "rules-v1", "k": 4}, "moves": [[0, 0]]}
        response = await self.client.post(
            "/api/search",
            json={"record": record, "simulations": 64, "workers": 2, "seed": 3},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["workers"], 2)
        self.assertEqual(sum(item["visits"] for item in payload["candidates"]), 64)

    async def test_search_budget_is_bounded(self) -> None:
        response = await self.client.post(
            "/api/search",
            json={"record": self.record, "simulations": 10, "workers": 1, "seed": 0},
        )
        self.assertEqual(response.status_code, 422)

    async def test_automatic_search_stream_is_progressive(self) -> None:
        record = {"rules": {"version": "rules-v1", "k": 4}, "moves": [[0, 0]]}
        position = Position.from_record(record)
        snapshots = [
            json.loads(line)
            for line in _stream_search_payloads(
                position,
                workers=2,
                max_simulations=384,
            )
        ]
        counts = [snapshot["simulations"] for snapshot in snapshots]
        self.assertEqual(counts, [128, 384])
        self.assertTrue(all(snapshot["workers"] == 2 for snapshot in snapshots))
        self.assertFalse(snapshots[0]["complete"])
        self.assertTrue(snapshots[-1]["complete"])

    async def test_automatic_search_rejects_manual_tuning(self) -> None:
        response = await self.client.post(
            "/api/search/stream",
            json={"record": self.record, "simulations": 256},
        )
        self.assertEqual(response.status_code, 422)

    async def test_automatic_search_rejects_terminal_position(self) -> None:
        record = {
            "rules": {"version": "rules-v1", "k": 3},
            "moves": [[0, 0], [10, 10], [1, 0], [11, 10], [2, 0]],
        }
        response = await self.client.post("/api/search/stream", json={"record": record})
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
