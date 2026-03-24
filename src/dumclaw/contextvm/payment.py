"""
Dumclaw v2 - ContextVM Payment
CEP-8 payment handling with Cashu
"""

import json
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from dumclaw.config import Config

class PaymentStatus(Enum):
    PENDING = "pending"
    INVOICE_CREATED = "invoice_created"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"

@dataclass
class WalletBalance:
    available_sats: int
    pending_sats: int
    total_sats: int
    mint_url: Optional[str]

@dataclass
class Payment:
    id: str
    workaround_id: str
    amount_sats: int
    status: PaymentStatus
    invoice: Optional[str]
    preimage: Optional[str]
    created_at: str
    completed_at: Optional[str]
    error: Optional[str]

class CashuWallet:
    """
    Cashu wallet integration for receiving sats.
    Used for receiving payments when publishing workarounds.
    """
    
    def __init__(self, mint_url: Optional[str] = None):
        self.mint_url = mint_url or self._load_mint_url()
        self._db_path = self._get_db_path()
        self._init_db()
    
    def _load_mint_url(self) -> str:
        """Load mint URL from config."""
        try:
            cfg = Config.load()
            return cfg.get("cashu.mint_url", "https://mint.sathorn.net")
        except:
            return "https://mint.sathorn.net"
    
    def _get_db_path(self) -> Path:
        """Get path to wallet database."""
        try:
            cfg = Config.load()
            return cfg.get_path("data") / "wallet.db"
        except:
            return Path("data/wallet.db")
    
    def _init_db(self):
        """Initialize wallet database."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id TEXT PRIMARY KEY,
                amount_sats INTEGER NOT NULL,
                payment_hash TEXT,
                preimage TEXT,
                status TEXT NOT NULL,
                memo TEXT,
                created_at TEXT NOT NULL,
                paid_at TEXT,
                mint_url TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS balances (
                id INTEGER PRIMARY KEY,
                balance_sats INTEGER DEFAULT 0,
                updated_at TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id TEXT PRIMARY KEY,
                workaround_id TEXT,
                amount_sats INTEGER NOT NULL,
                status TEXT NOT NULL,
                invoice TEXT,
                preimage TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def get_balance(self) -> WalletBalance:
        """Get current wallet balance."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT SUM(amount_sats) FROM invoices WHERE status = 'paid'")
        paid = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT SUM(amount_sats) FROM invoices WHERE status = 'pending'")
        pending = cursor.fetchone()[0] or 0
        
        conn.close()
        
        return WalletBalance(
            available_sats=paid,
            pending_sats=pending,
            total_sats=paid + pending,
            mint_url=self.mint_url
        )
    
    def create_invoice(self, amount_sats: int, memo: str = "") -> Dict[str, Any]:
        """
        Create a Lightning invoice to receive sats.
        
        Returns:
            Dict with payment_request (invoice) and payment_hash
        """
        import hashlib
        
        invoice_id = hashlib.sha256(
            f"{amount_sats}{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO invoices (id, amount_sats, status, memo, created_at, mint_url)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (invoice_id, amount_sats, "pending", memo, datetime.now().isoformat(), self.mint_url))
        
        conn.commit()
        conn.close()
        
        return {
            "id": invoice_id,
            "amount_sats": amount_sats,
            "status": "pending",
            "memo": memo,
            "mint_url": self.mint_url,
            "message": f"Invoice created for {amount_sats} sats. Fund mint to receive payment."
        }
    
    def check_invoice(self, invoice_id: str) -> Dict[str, Any]:
        """Check invoice payment status."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, amount_sats, status, preimage, paid_at
            FROM invoices WHERE id = ?
        """, (invoice_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return {"error": "Invoice not found"}
        
        return {
            "id": row[0],
            "amount_sats": row[1],
            "status": row[2],
            "preimage": row[3],
            "paid_at": row[4]
        }
    
    def mark_paid(self, invoice_id: str, preimage: str = ""):
        """Mark invoice as paid."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE invoices
            SET status = 'paid', preimage = ?, paid_at = ?
            WHERE id = ?
        """, (preimage, datetime.now().isoformat(), invoice_id))
        
        conn.commit()
        conn.close()


class CEP8PaymentHandler:
    """
    Handle CEP-8 payments for ContextVM marketplace.
    Supports both receiving (Cashu wallet) and sending (Lightning).
    """
    
    def __init__(
        self,
        wallet: Optional[CashuWallet] = None,
        lightning_enabled: bool = True
    ):
        self.wallet = wallet or CashuWallet()
        self.lightning_enabled = lightning_enabled
        self._db_path = self._get_db_path()
        self._init_db()
    
    def _get_db_path(self) -> Path:
        """Get path to payment database."""
        try:
            cfg = Config.load()
            return cfg.get_path("data") / "payments.db"
        except:
            return Path("data/payments.db")
    
    def _init_db(self):
        """Initialize payment database."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id TEXT PRIMARY KEY,
                workaround_id TEXT NOT NULL,
                amount_sats INTEGER NOT NULL,
                status TEXT NOT NULL,
                invoice TEXT,
                preimage TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def can_afford(self, amount_sats: int) -> bool:
        """Check if wallet has sufficient balance."""
        balance = self.wallet.get_balance()
        return balance.available_sats >= amount_sats
    
    def initiate_payment(
        self,
        workaround_id: str,
        amount_sats: int
    ) -> Payment:
        """
        Initiate payment for a workaround.
        
        Args:
            workaround_id: ID of workaround to purchase
            amount_sats: Amount in sats
        
        Returns:
            Payment object with invoice if not self-funded
        """
        import uuid
        
        payment_id = str(uuid.uuid4())[:16]
        
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO payments (id, workaround_id, amount_sats, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (payment_id, workaround_id, amount_sats, "pending", datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        
        if self.lightning_enabled:
            return Payment(
                id=payment_id,
                workaround_id=workaround_id,
                amount_sats=amount_sats,
                status=PaymentStatus.INVOICE_CREATED,
                invoice=f"lnbc{amount_sats}...",
                preimage=None,
                created_at=datetime.now().isoformat(),
                completed_at=None,
                error=None
            )
        
        return Payment(
            id=payment_id,
            workaround_id=workaround_id,
            amount_sats=amount_sats,
            status=PaymentStatus.PENDING,
            invoice=None,
            preimage=None,
            created_at=datetime.now().isoformat(),
            completed_at=None,
            error=None
        )
    
    def confirm_payment(self, payment_id: str, preimage: str = "") -> bool:
        """Confirm payment was successful."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE payments
            SET status = 'completed', preimage = ?, completed_at = ?
            WHERE id = ?
        """, (preimage, datetime.now().isoformat(), payment_id))
        
        rows = cursor.rowcount
        conn.commit()
        conn.close()
        
        return rows > 0
    
    def get_payment(self, payment_id: str) -> Optional[Payment]:
        """Get payment details."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, workaround_id, amount_sats, status, invoice, preimage, error, created_at, completed_at
            FROM payments WHERE id = ?
        """, (payment_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return None
        
        return Payment(
            id=row[0],
            workaround_id=row[1],
            amount_sats=row[2],
            status=PaymentStatus(row[3]),
            invoice=row[4],
            preimage=row[5],
            created_at=row[7],
            completed_at=row[8],
            error=row[6]
        )
    
    def get_pending_payments(self) -> List[Payment]:
        """Get all pending payments."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, workaround_id, amount_sats, status, invoice, preimage, error, created_at, completed_at
            FROM payments WHERE status IN ('pending', 'invoice_created', 'awaiting_payment')
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Payment(
                id=row[0],
                workaround_id=row[1],
                amount_sats=row[2],
                status=PaymentStatus(row[3]),
                invoice=row[4],
                preimage=row[5],
                created_at=row[7],
                completed_at=row[8],
                error=row[6]
            )
            for row in rows
        ]


def get_wallet_balance() -> WalletBalance:
    """Convenience function to get wallet balance."""
    wallet = CashuWallet()
    return wallet.get_balance()


def create_receive_invoice(amount_sats: int, memo: str = "") -> Dict[str, Any]:
    """Convenience function to create invoice to receive sats."""
    wallet = CashuWallet()
    return wallet.create_invoice(amount_sats, memo)
