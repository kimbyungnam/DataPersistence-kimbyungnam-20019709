import domain
import services
import storage


def test_packages_importable():
    assert domain is not None
    assert storage is not None
    assert services is not None
