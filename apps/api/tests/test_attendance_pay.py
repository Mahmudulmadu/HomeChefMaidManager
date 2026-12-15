def _staff_id(client):
    return client.get("/api/staff").json()[0]["id"]


def test_seeded_attendance_pattern(client):
    sid = _staff_id(client)
    grid = client.get(f"/api/staff/{sid}/attendance?month=2026-12").json()
    assert grid["staff_id"] == sid and grid["month"] == "2026-12" and len(grid["days"]) == 31
    status = {d["date"]: d["status"] for d in grid["days"] if d["status"]}
    # Thu 10 Dec: Sunday 6 Dec is a day off; 3 days ago (Mon 7) absent; 6 days ago (Fri 4) half day.
    assert status == {"2026-12-06": "day_off", "2026-12-07": "absent", "2026-12-04": "half_day"}


def test_attendance_drives_pay(client):
    sid = _staff_id(client)
    preview = client.get(f"/api/staff/{sid}/pay-preview?month=2026-12").json()
    assert preview["deduction_minor"] == 2903 and preview["net_minor"] == 57097
    assert preview["attendance_counts"]["absent"] == 1 and preview["attendance_counts"]["half_day"] == 1
    assert preview["rule"]

    r = client.put(f"/api/staff/{sid}/attendance/2026-12-09", json={"status": "absent", "note": "Sick"})
    assert r.json() == {"date": "2026-12-09", "status": "absent", "note": "Sick"}
    preview = client.get(f"/api/staff/{sid}/pay-preview?month=2026-12").json()
    assert preview["unpaid_days"] == 2.5 and preview["deduction_minor"] == 4839  # round(60000*2.5/31)=4838.71

    r = client.put(f"/api/staff/{sid}/attendance/2026-12-09", json={"status": None, "note": None})
    assert r.json() == {"date": "2026-12-09", "status": None, "note": None}
    assert client.get(f"/api/staff/{sid}/pay-preview?month=2026-12").json()["deduction_minor"] == 2903
    assert client.put(f"/api/staff/{sid}/attendance/2026-12-09",
                      json={"status": "sleeping", "note": None}).status_code == 422
    assert client.put(f"/api/staff/{sid}/attendance/not-a-date",
                      json={"status": "absent", "note": None}).status_code == 422


def test_pay_run_flow(client):
    sid = _staff_id(client)
    runs = client.get(f"/api/staff/{sid}/pay-runs").json()
    assert runs[0]["period"] == "2026-11" and runs[0]["status"] == "approved" and runs[0]["approved_at"]

    r = client.post(f"/api/staff/{sid}/pay-runs",
                    json={"month": "2026-12", "adjustments_minor": -2000, "adjustment_note": "Advance"})
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["kind"] == "salary_settlement" and card["status"] == "pending"
    assert card["details"]["net_minor"] == 60000 - 2903 - 2000
    runs = client.get(f"/api/staff/{sid}/pay-runs").json()
    assert runs[0]["period"] == "2026-12" and runs[0]["status"] == "awaiting_approval"

    approved = client.post(f"/api/approvals/{card['id']}/approve").json()
    assert approved["status"] == "approved"
    runs = client.get(f"/api/staff/{sid}/pay-runs").json()
    assert runs[0]["status"] == "approved" and runs[0]["approved_at"] and runs[0]["net_minor"] == 55097

    again = client.post(f"/api/staff/{sid}/pay-runs", json={"month": "2026-12", "adjustments_minor": None,
                                                           "adjustment_note": None})
    assert again.status_code == 409
    future = client.post(f"/api/staff/{sid}/pay-runs", json={"month": "2027-01", "adjustments_minor": None,
                                                            "adjustment_note": None})
    assert future.status_code == 422


def test_new_pay_request_replaces_pending_one(client):
    sid = _staff_id(client)
    first = client.post(f"/api/staff/{sid}/pay-runs", json={"month": "2026-12", "adjustments_minor": None,
                                                           "adjustment_note": None}).json()
    second = client.post(f"/api/staff/{sid}/pay-runs", json={"month": "2026-12", "adjustments_minor": 100,
                                                            "adjustment_note": "Bonus"}).json()
    pending = client.get("/api/approvals?status=pending").json()
    assert [c["id"] for c in pending] == [second["id"]]
    assert client.post(f"/api/approvals/{first['id']}/approve").status_code == 409
