from backend.app.routers import consult as consult_router


def _text_payload() -> dict:
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "general",
        "text": "Tengo tos seca desde hace dos dias",
        "context_hint": "sin alergias conocidas",
    }


def _audio_payload() -> dict:
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": "AAEC",
        "transcript_hint": "dolor de garganta",
    }


def _image_payload() -> dict:
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "medication",
        "format": "jpeg",
        "image_base64": "AAEC",
        "question": "identifica este prospecto",
        "ocr_hint": "paracetamol",
    }


def test_consult_async_text_enqueue_returns_202(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        consult_router,
        "check_and_consume_tenant_quota",
        lambda *_args, **_kwargs: {"allowed": True, "plan": "free", "remaining_minute": 1, "remaining_day": 1},
    )
    monkeypatch.setattr(consult_router, "enqueue_text_job", lambda _payload: "job-123")
    monkeypatch.setattr(consult_router, "build_signed_result_path", lambda _job_id, ttl_seconds=None: "/consult/async/jobs/job-123/result?exp=1&sig=test")

    response = client.post("/consult/async/text", json=_text_payload(), headers=auth_headers)

    assert response.status_code == 202
    body = response.json()
    assert body["job_id"] == "job-123"
    assert body["status"] == "queued"
    assert body["status_url"].endswith("/consult/async/jobs/job-123")
    assert body["events_url"].endswith("/consult/async/jobs/job-123/events")
    assert "sig=test" in body["result_url"]


def test_consult_async_status_returns_public_snapshot(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(
        consult_router,
        "get_job",
        lambda _job_id: {
            "job_id": "job-123",
            "device_id": "device-123",
            "status": "running",
        },
    )
    monkeypatch.setattr(
        consult_router,
        "get_public_job",
        lambda _job_id: {
            "job_id": "job-123",
            "status": "running",
            "stage": "processing",
            "progress": 65,
            "result_ready": False,
        },
    )

    response = client.get("/consult/async/jobs/job-123", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == "job-123"
    assert body["status"] == "running"
    assert body["stage"] == "processing"


def test_consult_async_status_rejects_cross_tenant_access(client, make_auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(
        consult_router,
        "get_job",
        lambda _job_id: {
            "job_id": "job-123",
            "device_id": "device-123",
            "tenant_id": "tenant-other",
            "status": "running",
        },
    )

    headers = make_auth_headers("device-123", role="user")
    response = client.get("/consult/async/jobs/job-123", headers=headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Tenant access forbidden"


def test_consult_async_audio_enqueue_returns_202(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        consult_router,
        "check_and_consume_tenant_quota",
        lambda *_args, **_kwargs: {"allowed": True, "plan": "free", "remaining_minute": 1, "remaining_day": 1},
    )
    monkeypatch.setattr(consult_router, "enqueue_audio_job", lambda _payload: "job-audio")
    monkeypatch.setattr(consult_router, "build_signed_result_path", lambda _job_id, ttl_seconds=None: "/consult/async/jobs/job-audio/result?exp=1&sig=test")

    response = client.post("/consult/async/audio", json=_audio_payload(), headers=auth_headers)
    assert response.status_code == 202
    body = response.json()
    assert body["job_id"] == "job-audio"
    assert body["modality"] == "audio"


def test_consult_async_image_enqueue_returns_202(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        consult_router,
        "check_and_consume_tenant_quota",
        lambda *_args, **_kwargs: {"allowed": True, "plan": "free", "remaining_minute": 1, "remaining_day": 1},
    )
    monkeypatch.setattr(consult_router, "enqueue_image_job", lambda _payload: "job-image")
    monkeypatch.setattr(consult_router, "build_signed_result_path", lambda _job_id, ttl_seconds=None: "/consult/async/jobs/job-image/result?exp=1&sig=test")

    response = client.post("/consult/async/image", json=_image_payload(), headers=auth_headers)
    assert response.status_code == 202
    body = response.json()
    assert body["job_id"] == "job-image"
    assert body["modality"] == "image"


def test_consult_async_result_returns_payload_with_signed_url(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(consult_router, "verify_signed_result", lambda _job_id, _exp, _sig: True)
    monkeypatch.setattr(
        consult_router,
        "get_job",
        lambda _job_id: {
            "job_id": "job-123",
            "device_id": "device-123",
            "status": "completed",
        },
    )
    monkeypatch.setattr(
        consult_router,
        "get_job_result",
        lambda _job_id: {
            "consult_id": "consult-1",
            "status": "completed",
            "response_text": "respuesta lista",
        },
    )

    response = client.get(
        "/consult/async/jobs/job-123/result?exp=9999999999&sig=0123456789abcdef",
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["consult_id"] == "consult-1"
    assert body["status"] == "completed"


def test_consult_async_text_rejected_when_feature_disabled(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: False)

    response = client.post("/consult/async/text", json=_text_payload(), headers=auth_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Feature 'async_consult' disabled for tenant"


def test_consult_async_text_rejected_when_quota_exceeded(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(consult_router, "is_tenant_feature_enabled", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        consult_router,
        "check_and_consume_tenant_quota",
        lambda *_args, **_kwargs: {
            "allowed": False,
            "plan": "free",
            "remaining_minute": 0,
            "remaining_day": 0,
            "per_minute_limit": 30,
            "per_day_limit": 500,
        },
    )

    response = client.post("/consult/async/text", json=_text_payload(), headers=auth_headers)
    assert response.status_code == 429
    assert "Tenant quota exceeded" in response.json()["detail"]
