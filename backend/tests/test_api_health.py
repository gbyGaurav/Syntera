def test_root_health(test_client):
    """Test GET /health endpoint."""
    response = test_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "syntera-backend"
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data


def test_api_v1_health(test_client):
    """Test GET /api/v1/health endpoint."""
    response = test_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "syntera-backend"
    assert data["api_version"] == "v1"
    assert "version" in data
    assert "timestamp" in data
