import pytest

from app import security as S


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com", "http://169.254.169.254/latest/meta-data", "javascript:alert(1)"])
def test_unsafe_urls_rejected(url):
    with pytest.raises(S.UnsafeURL):
        S.check_target_url(url)


def test_metadata_requests_blocked_mid_session():
    assert S.request_blocked("http://169.254.169.254/latest")
    assert not S.request_blocked("https://example.com/")


def test_secrets_round_trip_and_are_not_plaintext():
    enc = S.encrypt("sk-secret-123")
    assert enc.startswith("enc:") and "sk-secret" not in enc
    assert S.decrypt(enc) == "sk-secret-123"
    assert S.decrypt("legacy-plain") == "legacy-plain"


def test_basic_auth():
    import base64

    good = "Basic " + base64.b64encode(b"any:pw").decode()
    assert S.check_basic_auth(good, "pw")
    assert not S.check_basic_auth(good, "other")
    assert not S.check_basic_auth(None, "pw")
