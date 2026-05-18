def test_audio_requires_jwt(client) -> None:
    response = client.post(
        "/audio",
        json={
            "device_id": "device-123",
            "timestamp": 1,
            "sample_rate": 16000,
            "channels": 1,
            "audio_base64": "QUJDREVGR0hJSg==",
        },
    )
    assert response.status_code == 401


def test_audio_accepts_valid_jwt(client, auth_headers) -> None:
    response = client.post(
        "/audio",
        headers=auth_headers,
        json={
            "device_id": "device-123",
            "timestamp": 1,
            "sample_rate": 16000,
            "channels": 1,
            "audio_base64": "QUJDREVGR0hJSg==",
        },
    )
    assert response.status_code == 200
