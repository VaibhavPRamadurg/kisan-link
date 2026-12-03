"""Schema constraint, money rounding, and state-machine tests for Phase 5.1."""

from collections.abc import Generator
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.errors import AppError
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import Cart, CartItem, Order, OrderLine, OrderStatus
from app.domains.orders.state_machine import (
    compute_line_total_minor,
    validate_order_transition,
)
from app.domains.payments.models import (
    SIMULATED_PAYMENT_DISCLAIMER,
    SimulatedPaymentAttempt,
    SimulatedPaymentIntent,
    SimulatedPaymentStatus,
)
from app.domains.payments.state_machine import validate_simulated_payment_transition
from app.domains.products.models import Listing, ProduceUnit, Product


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def _seed_users_and_listing(db: Session) -> tuple[User, User, Product, Listing]:
    consumer = User(
        email=f"consumer.{uuid4().hex[:6]}@kisanlink.local",
        password_hash="argon2-placeholder",
        role=UserRole.CONSUMER.value,
        is_active=True,
    )
    farmer = User(
        email=f"farmer.{uuid4().hex[:6]}@kisanlink.local",
        password_hash="argon2-placeholder",
        role=UserRole.FARMER.value,
        is_active=True,
    )
    product = Product(
        slug=f"tomato-{uuid4().hex[:6]}",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add_all([consumer, farmer, product])
    db.flush()

    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Fresh Farm Tomato",
        price_minor=4500,
        currency="INR",
        unit=ProduceUnit.KG.value,
        location_label="Belagavi, Karnataka",
    )
    db.add(listing)
    db.flush()
    return consumer, farmer, product, listing


def test_orders_and_simulated_payment_tables_registered_on_metadata() -> None:
    expected = {
        "carts",
        "cart_items",
        "orders",
        "order_lines",
        "simulated_payment_intents",
        "simulated_payment_attempts",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_cart_order_and_simulated_payment_db_constraints(db_session: Session) -> None:
    consumer, farmer, product, listing = _seed_users_and_listing(db_session)

    # CartItem rejects non-positive quantity
    cart = Cart(consumer_id=consumer.id)
    db_session.add(cart)
    db_session.flush()
    db_session.add(CartItem(cart_id=cart.id, listing_id=listing.id, quantity=Decimal("0")))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # SimulatedPaymentIntent rejects is_simulated=False
    consumer, farmer, product, listing = _seed_users_and_listing(db_session)
    order = Order(
        consumer_id=consumer.id,
        idempotency_key="idem-1",
        status=OrderStatus.PENDING_SIMULATED_PAYMENT.value,
        currency="INR",
        subtotal_minor=9000,
        total_minor=9000,
        delivery_address_snapshot={"city": "Belagavi", "state": "Karnataka"},
    )
    db_session.add(order)
    db_session.flush()

    db_session.add(
        SimulatedPaymentIntent(
            order_id=order.id,
            consumer_id=consumer.id,
            amount_minor=9000,
            currency="INR",
            status=SimulatedPaymentStatus.SIMULATED_PENDING.value,
            is_simulated=False,
            disclaimer_text=SIMULATED_PAYMENT_DISCLAIMER,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Valid Order + OrderLine + SimulatedPaymentIntent + SimulatedPaymentAttempt persist cleanly
    consumer, farmer, product, listing = _seed_users_and_listing(db_session)
    order = Order(
        consumer_id=consumer.id,
        idempotency_key="idem-valid-1",
        status=OrderStatus.PENDING_SIMULATED_PAYMENT.value,
        currency="INR",
        subtotal_minor=9000,
        total_minor=9000,
        delivery_address_snapshot={"city": "Belagavi", "state": "Karnataka"},
    )
    db_session.add(order)
    db_session.flush()

    line = OrderLine(
        order_id=order.id,
        listing_id=listing.id,
        farmer_id=farmer.id,
        product_id=product.id,
        listing_title_snapshot=listing.title,
        product_name_snapshot=product.name,
        unit_snapshot=listing.unit,
        unit_price_minor_snapshot=listing.price_minor,
        quantity=Decimal("2.000"),
        line_total_minor=9000,
        currency="INR",
    )
    intent = SimulatedPaymentIntent(
        order_id=order.id,
        consumer_id=consumer.id,
        amount_minor=9000,
        currency="INR",
        status=SimulatedPaymentStatus.SIMULATED_PENDING.value,
        is_simulated=True,
        disclaimer_text=SIMULATED_PAYMENT_DISCLAIMER,
    )
    db_session.add_all([line, intent])
    db_session.flush()

    attempt = SimulatedPaymentAttempt(
        intent_id=intent.id,
        outcome=SimulatedPaymentStatus.SIMULATED_SUCCEEDED.value,
        is_simulated=True,
        actor_id=consumer.id,
    )
    db_session.add(attempt)
    db_session.commit()
    assert intent.is_simulated is True
    assert attempt.is_simulated is True


def test_money_line_total_rounding_uses_exact_decimal() -> None:
    # ₹45.00/kg * 2.5 kg = ₹112.50 (11250 paise)
    assert compute_line_total_minor(4500, Decimal("2.5")) == 11250
    # Half-up rounding: 333 paise * 0.5 = 166.5 -> 167 paise
    assert compute_line_total_minor(333, Decimal("0.5")) == 167
    # Rejects zero or negative
    with pytest.raises(AppError):
        compute_line_total_minor(0, Decimal("1"))
    with pytest.raises(AppError):
        compute_line_total_minor(4500, Decimal("0"))


def test_order_state_machine_enforces_valid_edges_and_roles() -> None:
    # Valid consumer confirmation & early cancellation
    validate_order_transition(
        OrderStatus.PENDING_SIMULATED_PAYMENT,
        OrderStatus.CONFIRMED,
        actor_role=UserRole.CONSUMER,
    )
    validate_order_transition(
        OrderStatus.CONFIRMED,
        OrderStatus.CANCELLED,
        actor_role=UserRole.CONSUMER,
    )

    # Consumer cannot cancel once preparing; admin can
    with pytest.raises(AppError) as consumer_cancel_exc:
        validate_order_transition(
            OrderStatus.PREPARING,
            OrderStatus.CANCELLED,
            actor_role=UserRole.CONSUMER,
        )
    assert consumer_cancel_exc.value.status_code == 403
    validate_order_transition(
        OrderStatus.PREPARING,
        OrderStatus.CANCELLED,
        actor_role=UserRole.ADMIN,
    )

    # Farmer advances fulfillment; consumer cannot
    validate_order_transition(
        OrderStatus.CONFIRMED,
        OrderStatus.PREPARING,
        actor_role=UserRole.FARMER,
    )
    with pytest.raises(AppError) as consumer_fulfill_exc:
        validate_order_transition(
            OrderStatus.CONFIRMED,
            OrderStatus.PREPARING,
            actor_role=UserRole.CONSUMER,
        )
    assert consumer_fulfill_exc.value.status_code == 403

    # Terminal states cannot revert
    for terminal in (OrderStatus.COMPLETED, OrderStatus.CANCELLED):
        with pytest.raises(AppError) as term_exc:
            validate_order_transition(
                terminal,
                OrderStatus.CONFIRMED,
                actor_role=UserRole.ADMIN,
            )
        assert term_exc.value.status_code == 409


def test_simulated_payment_state_machine_prevents_silent_reversion() -> None:
    validate_simulated_payment_transition(
        SimulatedPaymentStatus.SIMULATED_PENDING,
        SimulatedPaymentStatus.SIMULATED_FAILED,
    )
    validate_simulated_payment_transition(
        SimulatedPaymentStatus.SIMULATED_FAILED,
        SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
    )
    validate_simulated_payment_transition(
        SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
        SimulatedPaymentStatus.SIMULATED_REFUNDED,
    )

    # Succeeded cannot silently revert to pending or failed
    with pytest.raises(AppError) as revert_exc:
        validate_simulated_payment_transition(
            SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
            SimulatedPaymentStatus.SIMULATED_FAILED,
        )
    assert revert_exc.value.status_code == 409

    # Refunded & cancelled are terminal
    for terminal in (
        SimulatedPaymentStatus.SIMULATED_CANCELLED,
        SimulatedPaymentStatus.SIMULATED_REFUNDED,
    ):
        with pytest.raises(AppError):
            validate_simulated_payment_transition(
                terminal,
                SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
            )
