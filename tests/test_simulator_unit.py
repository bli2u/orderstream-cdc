from src.simulator import __main__ as simulator


def test_f01_business_sequence(monkeypatch):
    actions = []
    monkeypatch.setattr(
        simulator, "create_order",
        lambda conn, order_id, amount: actions.append(("order", order_id, amount)),
    )
    monkeypatch.setattr(
        simulator, "pay",
        lambda conn, order_id, payment_id, status:
            actions.append(("pay", order_id, payment_id, status)),
    )
    monkeypatch.setattr(
        simulator, "ship",
        lambda conn, order_id: actions.append(("ship", order_id)),
    )

    simulator.fixture(None, "F01")

    assert [item[2] for item in actions if item[0] == "order"] == [
        50000, 20000, 10000
    ]
    assert [item[-1] for item in actions if item[0] == "pay"] == [
        "failed", "succeeded", "succeeded", "failed"
    ]
    assert [item for item in actions if item[0] == "ship"] == [
        ("ship", "F01-A")
    ]


def test_batch_is_repeatable(monkeypatch):
    def collect():
        actions = []
        monkeypatch.setattr(
            simulator, "create_order",
            lambda conn, order_id, amount: actions.append(("order", order_id, amount)),
        )
        monkeypatch.setattr(
            simulator, "pay",
            lambda conn, order_id, payment_id, status:
                actions.append(("pay", order_id, payment_id, status)),
        )
        monkeypatch.setattr(
            simulator, "ship",
            lambda conn, order_id: actions.append(("ship", order_id)),
        )
        simulator.batch(None, 5, 42, "TEST")
        return actions

    first = collect()
    second = collect()
    assert first == second
    assert sum(item[0] == "order" for item in first) == 5
    assert sum(item[0] == "ship" for item in first) == 2
