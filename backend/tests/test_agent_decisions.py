import pytest

from tests.test_flows import confirm


@pytest.mark.parametrize("action,status", [("release", "RELEASED"), ("cancel", "CANCELLED")])
def test_explicit_reason_trimmed_and_preserved(client, operator_client, action, status):
    payment = confirm(client)
    response = operator_client.post(
        f"/api/agent/holds/{payment['id']}/{action}",
        json={"agent": "Spoofed Name", "reason": "  Explicit review  "},
    )
    assert response.status_code == 200
    assert response.json()["status"] == status
    events = operator_client.get(f"/api/audit/{payment['id']}").json()
    decision = next(e for e in events if e["action"] == status)
    # Audit actor must come from verified Firebase token, ignoring any spoofed body field.
    assert decision["actor"] == "agent:operator-user"
    assert decision["details"]["reason"] == "Explicit review"


def test_blank_reason_is_rejected(client, operator_client):
    payment = confirm(client)
    response = operator_client.post(
        f"/api/agent/holds/{payment['id']}/release",
        json={"reason": "   "},
    )
    assert response.status_code == 422
    assert client.get(f"/api/payments/{payment['id']}").json()["status"] == "HELD"
