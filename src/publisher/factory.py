from src.models.account import Account
from src.publisher.base import CapabilityNotSupported, ThreadsPublisher
from src.publisher.official.client import OfficialThreadsClient
from src.publisher.official.publisher import OfficialPublisher


def get_publisher(account: Account) -> ThreadsPublisher:
    """Chọn backend theo `account.backend`."""
    if account.backend == "official":
        return OfficialPublisher(OfficialThreadsClient(account.access_token), account.threads_user_id)
    if account.backend == "cookie":
        raise CapabilityNotSupported("Backend cookie chưa được cài đặt")
    raise CapabilityNotSupported(f"Backend không hỗ trợ: {account.backend}")
