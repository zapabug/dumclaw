"""
Dumclaw v2 - ContextVM Integration
Connect to ContextVM marketplace for workarounds and skills
"""

from .client import (
    CVMIClient,
    CVMIConfig,
    CVMIInstallStatus,
    get_client,
    check_installation,
)

from .search import (
    MarketplaceSearcher,
    SearchResult,
    WorkaroundMatch,
    SkillMatch,
    Category,
    search_marketplace,
)

from .publish import (
    WorkaroundPublisher,
    PublishedWorkaround,
    PublishResult,
    publish_workaround,
)

from .payment import (
    CashuWallet,
    CEP8PaymentHandler,
    WalletBalance,
    Payment,
    PaymentStatus,
    get_wallet_balance,
    create_receive_invoice,
)

__all__ = [
    # Client
    "CVMIClient",
    "CVMIConfig",
    "CVMIInstallStatus",
    "get_client",
    "check_installation",
    
    # Search
    "MarketplaceSearcher",
    "SearchResult",
    "WorkaroundMatch",
    "SkillMatch",
    "Category",
    "search_marketplace",
    
    # Publish
    "WorkaroundPublisher",
    "PublishedWorkaround",
    "PublishResult",
    "publish_workaround",
    
    # Payment
    "CashuWallet",
    "CEP8PaymentHandler",
    "WalletBalance",
    "Payment",
    "PaymentStatus",
    "get_wallet_balance",
    "create_receive_invoice",
]
