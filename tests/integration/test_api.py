import pytest


def test_auth_endpoints(client):
    # Test login endpoint
    response = client.post("/api/v1/auth/login")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test logout endpoint
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test refresh token endpoint
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert "message" in response.json()


def test_users_endpoints(client):
    # Test get users endpoint
    response = client.get("/api/v1/users/")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test get specific user endpoint
    response = client.get("/api/v1/users/1")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test create user endpoint
    response = client.post("/api/v1/users/")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test update user endpoint
    response = client.put("/api/v1/users/1")
    assert response.status_code == 200
    assert "message" in response.json()

    # Test delete user endpoint
    response = client.delete("/api/v1/users/1")
    assert response.status_code == 200
    assert "message" in response.json()