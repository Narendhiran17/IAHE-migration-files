"""
SQLAlchemy ORM Models for the 6-Schema PostgreSQL Integration Platform.
Schemas:
  1. netsuite_raw
  2. staging
  3. core
  4. integration
  5. cdc
  6. audit
"""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CHAR,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.connectors.postgres.session import Base


# ==============================================================================
# 1. SCHEMA: netsuite_raw
# ==============================================================================
class RawRecord(Base):
    __tablename__ = "raw_records"
    __table_args__ = (
        UniqueConstraint("source_system", "entity_type", "netsuite_id", name="uq_raw_source_entity_id"),
        Index("idx_raw_entity_lmd", "entity_type", "netsuite_last_modified"),
        {"schema": "netsuite_raw"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(32), default="netsuite", nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    netsuite_id: Mapped[str] = mapped_column(String(64), nullable=False)
    netsuite_last_modified: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    raw_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    payload_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ==============================================================================
# 2. SCHEMA: staging
# ==============================================================================
class StgCustomer(Base):
    __tablename__ = "stg_customers"
    __table_args__ = (
        UniqueConstraint("run_id", "netsuite_id", name="uq_stg_cust_run_ns"),
        Index("idx_stg_cust_status", "run_id", "validation_status"),
        {"schema": "staging"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    netsuite_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(128))
    company_name: Mapped[Optional[str]] = mapped_column(String(255))
    first_name: Mapped[Optional[str]] = mapped_column(String(128))
    last_name: Mapped[Optional[str]] = mapped_column(String(128))
    alt_name: Mapped[Optional[str]] = mapped_column(String(255))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(64))
    mobile_phone: Mapped[Optional[str]] = mapped_column(String(64))
    is_person: Mapped[Optional[bool]] = mapped_column(Boolean)
    is_inactive: Mapped[Optional[bool]] = mapped_column(Boolean)
    entity_status: Mapped[Optional[str]] = mapped_column(String(64))
    currency_code: Mapped[Optional[str]] = mapped_column(CHAR(3))
    balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    overdue_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    addresses_json: Mapped[Optional[list]] = mapped_column(JSONB)
    validation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="VALID")
    validation_errors: Mapped[Optional[list]] = mapped_column(JSONB)
    source_last_modified: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    staged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ==============================================================================
# 3. SCHEMA: core (Level 1 Customer Master + Lookups + Addresses)
# ==============================================================================
class CoreNsEntityStatus(Base):
    __tablename__ = "ns_entity_statuses"
    __table_args__ = ({"schema": "core"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)


class CoreNsCustomList(Base):
    __tablename__ = "ns_custom_lists"
    __table_args__ = (
        UniqueConstraint("list_type", "netsuite_value_id", name="uq_ns_custom_list_type_val"),
        {"schema": "core"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    list_type: Mapped[str] = mapped_column(String(64), nullable=False)
    netsuite_value_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class CoreCustomer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("netsuite_id", name="uq_core_customers_ns_id"),
        Index("idx_core_customers_entity_id", "netsuite_entity_id"),
        Index("idx_core_customers_updated", "updated_at"),
        {"schema": "core"},
    )

    # Identity & Sync
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    netsuite_id: Mapped[str] = mapped_column(String(64), nullable=False)
    netsuite_entity_id: Mapped[Optional[str]] = mapped_column(String(128))
    external_id: Mapped[Optional[str]] = mapped_column(String(128))
    customer_type: Mapped[str] = mapped_column(String(16), nullable=False, default="INDIVIDUAL")
    is_person: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Name & Title
    salutation: Mapped[Optional[str]] = mapped_column(String(32))
    first_name: Mapped[Optional[str]] = mapped_column(String(128))
    middle_name: Mapped[Optional[str]] = mapped_column(String(128))
    last_name: Mapped[Optional[str]] = mapped_column(String(128))
    company_name: Mapped[Optional[str]] = mapped_column(String(255))
    alt_name: Mapped[Optional[str]] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[Optional[str]] = mapped_column(String(128))
    professional_title: Mapped[Optional[str]] = mapped_column(String(128))
    title: Mapped[Optional[str]] = mapped_column(String(128))
    ui_id_number: Mapped[Optional[int]] = mapped_column(BigInteger)
    license_notes: Mapped[Optional[str]] = mapped_column(Text)

    # Contact
    email: Mapped[Optional[str]] = mapped_column(String(255))
    alt_email: Mapped[Optional[str]] = mapped_column(String(255))
    bad_email_address: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unsubscribed_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(64))
    mobile_phone: Mapped[Optional[str]] = mapped_column(String(64))
    home_phone: Mapped[Optional[str]] = mapped_column(String(64))
    alt_phone: Mapped[Optional[str]] = mapped_column(String(64))
    fax: Mapped[Optional[str]] = mapped_column(String(64))
    website: Mapped[Optional[str]] = mapped_column(String(255))
    url: Mapped[Optional[str]] = mapped_column(String(255))

    # Status & Org (with Lookup FKs)
    entity_status_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("core.ns_entity_statuses.id", ondelete="SET NULL")
    )
    stage: Mapped[Optional[str]] = mapped_column(String(32))
    therapist_status_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("core.ns_custom_lists.id", ondelete="SET NULL")
    )
    default_billing_address_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_addresses.id", ondelete="SET NULL", use_alter=True, name="fk_cust_def_bill_addr")
    )
    default_shipping_address_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_addresses.id", ondelete="SET NULL", use_alter=True, name="fk_cust_def_ship_addr")
    )

    # Header Info & Preferences (Screenshot 1)
    preferred_pronoun_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("core.ns_custom_lists.id", ondelete="SET NULL")
    )
    graduation_date: Mapped[Optional[date]] = mapped_column(Date)
    texting_preference_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("core.ns_custom_lists.id", ondelete="SET NULL")
    )
    bad_address: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    no_postal_promotions: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    iahp_listing_status_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("core.ns_custom_lists.id", ondelete="SET NULL")
    )
    iahp_expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    iahp_auto_renew: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    name_source: Mapped[Optional[str]] = mapped_column(String(255))
    curriculum_removal: Mapped[Optional[str]] = mapped_column(Text)
    seminar_location_preference: Mapped[Optional[str]] = mapped_column(Text)
    past_due_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text)

    # Level 2 Related List Section Foreign Keys (Screenshot 2)
    sales_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="SET NULL", use_alter=True, name="fk_cust_sales")
    )
    general_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="SET NULL", use_alter=True, name="fk_cust_general")
    )
    info_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_info.id", ondelete="SET NULL", use_alter=True, name="fk_cust_info")
    )
    financial_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="SET NULL", use_alter=True, name="fk_cust_financial")
    )
    staff_qual_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="SET NULL", use_alter=True, name="fk_cust_staff_qual")
    )
    marketing_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="SET NULL", use_alter=True, name="fk_cust_marketing")
    )
    access_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_portal_access.id", ondelete="SET NULL", use_alter=True, name="fk_cust_access")
    )
    custom_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_custom_fields.id", ondelete="SET NULL", use_alter=True, name="fk_cust_custom")
    )
    affiliation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_affiliations.id", ondelete="SET NULL", use_alter=True, name="fk_cust_affiliation")
    )
    translation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_translations.id", ondelete="SET NULL", use_alter=True, name="fk_cust_translation")
    )
    qualification_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_qualifications.id", ondelete="SET NULL", use_alter=True, name="fk_cust_qualification")
    )
    cert_cklist_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customer_cert_cklist.id", ondelete="SET NULL", use_alter=True, name="fk_cust_cert_cklist")
    )

    # Versioning
    payload_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    source_created_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    addresses: Mapped[list["CoreCustomerAddress"]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
        foreign_keys="CoreCustomerAddress.customer_id",
    )


class CoreCustomerAddress(Base):
    __tablename__ = "customer_addresses"
    __table_args__ = (
        UniqueConstraint("customer_id", "netsuite_address_id", name="uq_core_cust_addr"),
        {"schema": "core"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False
    )
    netsuite_address_id: Mapped[str] = mapped_column(String(64), nullable=False)
    is_default_billing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_default_shipping: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    addr1: Mapped[Optional[str]] = mapped_column(String(255))
    addr2: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[Optional[str]] = mapped_column(String(128))
    state: Mapped[Optional[str]] = mapped_column(String(64))
    zip: Mapped[Optional[str]] = mapped_column(String(32))
    country: Mapped[Optional[str]] = mapped_column(String(64))

    customer: Mapped["CoreCustomer"] = relationship(
        back_populates="addresses",
        foreign_keys=[customer_id],
    )


# ==============================================================================
# LEVEL 2: Related List Tables (All linked to core.customers.id via FK)
# ==============================================================================
class CoreCustomerPei(Base):
    __tablename__ = "customer_pei"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_pei_id", name="uq_l2_cust_pei"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_pei_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    message: Mapped[Optional[str]] = mapped_column(Text)
    is_blocking: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    curriculum_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    seminar_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    seminar_name: Mapped[Optional[str]] = mapped_column(String(255))
    owner_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    owner_name: Mapped[Optional[str]] = mapped_column(String(255))
    date_last_class: Mapped[Optional[date]] = mapped_column(Date)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerSales(Base):
    __tablename__ = "customer_sales"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_sales"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    sales_rep_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    territory_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    buying_reason_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    buying_timeframe_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    sales_readiness_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    estimated_budget: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    is_budget_approved: Mapped[Optional[bool]] = mapped_column(Boolean)
    probability: Mapped[Optional[Decimal]] = mapped_column(Numeric(7, 4))
    first_order_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_order_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    first_sale_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_sale_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    epp_rep: Mapped[Optional[str]] = mapped_column(String(255))
    # Sub-sections inside Sales (Level 3)
    user_notes_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    items_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    events_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    transactions_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    messages_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    opportunities_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    vouchers_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    upsell_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    date_conflict_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tasks_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    calls_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerGeneral(Base):
    __tablename__ = "customer_general"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_general"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    subsidiary_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    parent_customer_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    top_level_parent_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    date_lead: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_prospect: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_conversion: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_closed: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Sub-sections inside General (Level 3)
    activities_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    system_notes_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    files_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    bulk_merge_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    subcustomers_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    time_tracking_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerInfo(Base):
    __tablename__ = "customer_info"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_info"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    gender_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    gender: Mapped[Optional[str]] = mapped_column(String(32))
    birth_date: Mapped[Optional[date]] = mapped_column(Date)
    category_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    job_title: Mapped[Optional[str]] = mapped_column(String(255))
    print_on_check_as: Mapped[Optional[str]] = mapped_column(String(255))
    alt_phone: Mapped[Optional[str]] = mapped_column(String(64))
    alt_email: Mapped[Optional[str]] = mapped_column(String(255))
    # Middle & Right Columns (Info)
    comments: Mapped[Optional[str]] = mapped_column(Text)
    date_created: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    image_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    email_preference: Mapped[Optional[str]] = mapped_column(String(64))
    send_tx_email: Mapped[Optional[bool]] = mapped_column(Boolean)
    send_tx_print: Mapped[Optional[bool]] = mapped_column(Boolean)
    send_tx_fax: Mapped[Optional[bool]] = mapped_column(Boolean)
    other_relationships: Mapped[Optional[str]] = mapped_column(String(255))
    hear_about_us_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    alt_name: Mapped[Optional[str]] = mapped_column(String(255))
    emergency_contact_info: Mapped[Optional[str]] = mapped_column(Text)
    family_personal: Mapped[Optional[str]] = mapped_column(Text)
    diagnosis: Mapped[Optional[str]] = mapped_column(Text)
    parent_or_guardian_first: Mapped[Optional[str]] = mapped_column(String(128))
    parent_or_guardian_last: Mapped[Optional[str]] = mapped_column(String(128))
    authored_articles: Mapped[Optional[bool]] = mapped_column(Boolean)
    authored_book: Mapped[Optional[bool]] = mapped_column(Boolean)
    products_i_recommend: Mapped[Optional[str]] = mapped_column(Text)
    professional_category: Mapped[Optional[str]] = mapped_column(String(255))
    professional_specialty: Mapped[Optional[str]] = mapped_column(String(255))
    # Sub-sections inside Info (Level 3)
    course_available_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    class_taken_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    class_registered_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    course_prospect_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerLicense(Base):
    __tablename__ = "customer_licenses"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_license_id", name="uq_l2_cust_lic"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_license_id: Mapped[str] = mapped_column(String(64), nullable=False)
    license_number: Mapped[Optional[str]] = mapped_column(String(128))
    state_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    state_code: Mapped[Optional[str]] = mapped_column(String(32))
    state_name: Mapped[Optional[str]] = mapped_column(String(64))
    customer_state: Mapped[Optional[str]] = mapped_column(String(32))
    expire_date: Mapped[Optional[date]] = mapped_column(Date)
    prof_category_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    prof_category_name: Mapped[Optional[str]] = mapped_column(String(255))
    professional_category: Mapped[Optional[str]] = mapped_column(String(255))
    professional_specialty: Mapped[Optional[str]] = mapped_column(String(255))
    professional_title_email_display: Mapped[Optional[str]] = mapped_column(String(255))
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerFinancial(Base):
    __tablename__ = "customer_financials"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_fin"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    currency_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    currency_code: Mapped[Optional[str]] = mapped_column(CHAR(3))
    receivables_account_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    receivables_account: Mapped[Optional[str]] = mapped_column(String(255))
    default_bank_account_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    override_currency_format: Mapped[Optional[bool]] = mapped_column(Boolean)
    display_symbol: Mapped[Optional[str]] = mapped_column(String(16))
    tax_reg_number: Mapped[Optional[str]] = mapped_column(String(128))
    account_number: Mapped[Optional[str]] = mapped_column(String(128))
    terms_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    credit_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    credit_hold: Mapped[Optional[str]] = mapped_column(String(32))
    balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    overdue_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_overdue_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    days_overdue: Mapped[Optional[int]] = mapped_column(BigInteger)
    consolidated_days_overdue: Mapped[Optional[int]] = mapped_column(BigInteger)
    deposit_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_deposit_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    unbilled_orders: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_unbilled_orders: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    # Middle Column (Financial)
    price_level_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    price_level: Mapped[Optional[str]] = mapped_column(String(255))
    pref_cc_processor_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    ship_complete: Mapped[Optional[bool]] = mapped_column(Boolean)
    taxable: Mapped[Optional[bool]] = mapped_column(Boolean)
    tax_item_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    resale_number: Mapped[Optional[str]] = mapped_column(String(128))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    # Right Column (Financial)
    reminder_days: Mapped[Optional[int]] = mapped_column(BigInteger)
    shipping_item_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    shipping_item: Mapped[Optional[str]] = mapped_column(String(255))
    shipping_carrier: Mapped[Optional[str]] = mapped_column(String(64))
    shipping_carrier_name: Mapped[Optional[str]] = mapped_column(String(128))
    partner_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    third_party_acct: Mapped[Optional[str]] = mapped_column(String(128))
    third_party_zip: Mapped[Optional[str]] = mapped_column(String(32))
    third_party_country: Mapped[Optional[str]] = mapped_column(String(64))
    third_party_country_name: Mapped[Optional[str]] = mapped_column(String(128))
    third_party_carrier: Mapped[Optional[str]] = mapped_column(String(64))
    # Aging Buckets
    aging_current: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    aging_1_30: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    aging_31_60: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    aging_61_90: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    aging_over_90: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_aging_current: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_aging_1_30: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_aging_31_60: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_aging_61_90: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    consolidated_aging_over_90: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    # Sub-sections inside Financial (Level 3)
    payment_info_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    group_pricing_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    item_pricing_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    fortis_instruments_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerStaffQualification(Base):
    __tablename__ = "customer_staff_qualifications"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_staff_qual"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    therapist_name: Mapped[Optional[str]] = mapped_column(String(255))
    therapy_program_role: Mapped[Optional[str]] = mapped_column(String(255))
    medallion_expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    developed_bi_curric: Mapped[Optional[bool]] = mapped_column(Boolean)
    cs_certified_by_satellite: Mapped[Optional[bool]] = mapped_column(Boolean)
    lccho_handson_passed: Mapped[Optional[bool]] = mapped_column(Boolean)
    # Left Column (Staff Qual)
    lanyard_pin: Mapped[Optional[str]] = mapped_column(String(128))
    promotional_sponsor: Mapped[Optional[str]] = mapped_column(String(255))
    recommend_to_ta: Mapped[Optional[str]] = mapped_column(Text)
    teaching_assistant: Mapped[Optional[str]] = mapped_column(Text)
    certified_qual_to_ta: Mapped[Optional[str]] = mapped_column(Text)
    recommend_sg_leader: Mapped[Optional[str]] = mapped_column(Text)
    study_group_leader: Mapped[Optional[str]] = mapped_column(Text)
    speaker: Mapped[Optional[str]] = mapped_column(Text)
    recommended_presenter: Mapped[Optional[str]] = mapped_column(Text)
    presenter: Mapped[Optional[str]] = mapped_column(Text)
    certified_presenter: Mapped[Optional[str]] = mapped_column(Text)
    certification_examiner: Mapped[Optional[str]] = mapped_column(Text)
    # Right Column (Staff Qual)
    apprentice_applicant: Mapped[Optional[str]] = mapped_column(String(255))
    apprentice_approved: Mapped[Optional[str]] = mapped_column(String(255))
    teacher: Mapped[Optional[str]] = mapped_column(Text)
    local_no_per_diem: Mapped[Optional[str]] = mapped_column(String(255))
    satellite_teacher_affiliation: Mapped[Optional[str]] = mapped_column(String(255))
    sponsor: Mapped[Optional[str]] = mapped_column(Text)
    satellite: Mapped[Optional[str]] = mapped_column(String(255))
    affiliate_managed_countries: Mapped[Optional[str]] = mapped_column(Text)
    mentor: Mapped[Optional[str]] = mapped_column(Text)
    products_i_recommend: Mapped[Optional[str]] = mapped_column(Text)
    no_class_add_emails: Mapped[Optional[str]] = mapped_column(Text)
    old_ui_classes_taught: Mapped[Optional[str]] = mapped_column(Text)
    old_bi_classes_taught: Mapped[Optional[str]] = mapped_column(Text)
    teacher_vase_stones_notes: Mapped[Optional[str]] = mapped_column(Text)
    teacher_pay_notes: Mapped[Optional[str]] = mapped_column(Text)
    levels_taught: Mapped[Optional[str]] = mapped_column(String(64))
    authored_book: Mapped[Optional[bool]] = mapped_column(Boolean)
    authored_articles: Mapped[Optional[bool]] = mapped_column(Boolean)
    can_teach_30: Mapped[Optional[bool]] = mapped_column(Boolean)
    # Sub-sections inside Staff Qual (Level 3)
    ta_certification_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    demo_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tx_certified_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    personal_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    study_group_info_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerMarketing(Base):
    __tablename__ = "customer_marketing"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_mkt"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    global_subscription_status: Mapped[Optional[int]] = mapped_column(BigInteger)
    global_subscription_status_name: Mapped[Optional[str]] = mapped_column(String(64))
    unsubscribe: Mapped[Optional[bool]] = mapped_column(Boolean)
    lead_source_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    lead_source: Mapped[Optional[str]] = mapped_column(String(255))
    campaign_event_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    campaign_event: Mapped[Optional[str]] = mapped_column(String(255))
    hear_about_us_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    web_lead: Mapped[Optional[str]] = mapped_column(String(64))
    referrer_1st_visit: Mapped[Optional[str]] = mapped_column(String(512))
    search_keywords_1st_visit: Mapped[Optional[str]] = mapped_column(String(512))
    clickstream_1st_visit: Mapped[Optional[str]] = mapped_column(Text)
    # Middle Column (Marketing)
    visits: Mapped[Optional[int]] = mapped_column(BigInteger)
    last_page_visited: Mapped[Optional[str]] = mapped_column(String(255))
    first_visit: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_visit: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Right Column (Marketing)
    bi_opt_out_upledger_only: Mapped[Optional[bool]] = mapped_column(Boolean)
    ui_opt_out_barral_only: Mapped[Optional[bool]] = mapped_column(Boolean)
    csm_2009_drawing: Mapped[Optional[bool]] = mapped_column(Boolean)
    free_vm1_drawing_entry: Mapped[Optional[bool]] = mapped_column(Boolean)
    free_nm1_drawing_entry: Mapped[Optional[bool]] = mapped_column(Boolean)
    referrals_free_nm1_extra_entry: Mapped[Optional[str]] = mapped_column(String(255))
    # Sub-sections inside Marketing (Level 3)
    keywords_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    referrer_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    campaigns_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    online_forms_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    page_hits_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    subscription_history_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    hosted_page_hits_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    cart_contents_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    click_streams_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    item_orders_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))


class CoreCustomerPortalAccess(Base):
    __tablename__ = "customer_portal_access"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_access"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    give_access: Mapped[Optional[bool]] = mapped_column(Boolean)
    role: Mapped[Optional[str]] = mapped_column(String(255))
    olv_cscorepak_access_date: Mapped[Optional[date]] = mapped_column(Date)
    olv_vmcorepak_access_date: Mapped[Optional[date]] = mapped_column(Date)
    olv_notes: Mapped[Optional[str]] = mapped_column(Text)
    visits: Mapped[Optional[int]] = mapped_column(BigInteger)
    first_visit: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_visit: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_page_visited: Mapped[Optional[str]] = mapped_column(String(255))
    referrer: Mapped[Optional[str]] = mapped_column(String(255))
    clickstream: Mapped[Optional[str]] = mapped_column(Text)
    web_lead: Mapped[Optional[str]] = mapped_column(String(64))
    assigned_website_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    source_website_id: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerCustomField(Base):
    __tablename__ = "customer_custom_fields"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_custom"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    custentity1: Mapped[Optional[bool]] = mapped_column(Boolean)
    demo_type_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    lanyard_pin: Mapped[Optional[str]] = mapped_column(String(128))
    olv_notes: Mapped[Optional[str]] = mapped_column(Text)
    olv_cscorepak_access_date: Mapped[Optional[date]] = mapped_column(Date)
    olv_vmcorepak_access_date: Mapped[Optional[date]] = mapped_column(Date)
    me_sc_surcharge_exempted: Mapped[Optional[bool]] = mapped_column(Boolean)
    epp_rep: Mapped[Optional[str]] = mapped_column(String(255))
    local_no_per_diem: Mapped[Optional[str]] = mapped_column(String(255))
    free_ns1_drawing_entry: Mapped[Optional[bool]] = mapped_column(Boolean)
    free_vm1_drawing_entry: Mapped[Optional[bool]] = mapped_column(Boolean)
    csm_2009_drawing: Mapped[Optional[bool]] = mapped_column(Boolean)
    fortis_contact_id: Mapped[Optional[str]] = mapped_column(String(128))
    merchante_async_notif_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    fortis_onboarding_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerAffiliation(Base):
    __tablename__ = "customer_affiliations"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_affil"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    satellite: Mapped[Optional[str]] = mapped_column(String(255))
    satellite_affiliation: Mapped[Optional[str]] = mapped_column(String(255))
    affiliate_mgd_countries: Mapped[Optional[str]] = mapped_column(Text)
    association_member: Mapped[Optional[str]] = mapped_column(String(255))
    iahp_membership_start_date: Mapped[Optional[date]] = mapped_column(Date)
    anniversary_bi: Mapped[Optional[date]] = mapped_column(Date)
    anniversary_uii: Mapped[Optional[date]] = mapped_column(Date)
    promotional_sponsor: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerMeetingSite(Base):
    __tablename__ = "customer_meeting_sites"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_mtg_site_id", name="uq_l2_cust_mtg"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_mtg_site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    meeting_site: Mapped[Optional[str]] = mapped_column(String(255))
    av_details: Mapped[Optional[str]] = mapped_column(Text)
    catering_availability: Mapped[Optional[str]] = mapped_column(Text)
    display_area: Mapped[Optional[str]] = mapped_column(Text)
    display_table_avail: Mapped[Optional[str]] = mapped_column(Text)
    mtg_site_rates: Mapped[Optional[str]] = mapped_column(Text)
    parking: Mapped[Optional[str]] = mapped_column(Text)
    room_sizes: Mapped[Optional[str]] = mapped_column(Text)
    scheduling_criteria: Mapped[Optional[str]] = mapped_column(Text)
    tx_table_avail: Mapped[Optional[str]] = mapped_column(Text)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerTranslation(Base):
    __tablename__ = "customer_translations"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_trans"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    spoken_languages: Mapped[Optional[str]] = mapped_column(String(255))
    written_languages: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerQualification(Base):
    __tablename__ = "customer_qualifications"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_qual"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    apprentice_applicant: Mapped[Optional[str]] = mapped_column(String(255))
    apprentice_approved: Mapped[Optional[str]] = mapped_column(String(255))
    additional_certifications: Mapped[Optional[str]] = mapped_column(Text)
    course_available_raw: Mapped[Optional[str]] = mapped_column(Text)
    course_prospect_raw: Mapped[Optional[str]] = mapped_column(Text)
    estimated_budget: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    is_budget_approved: Mapped[Optional[bool]] = mapped_column(Boolean)
    sales_readiness_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    buying_reason_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    buying_timeframe_id: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerWorkflow(Base):
    __tablename__ = "customer_workflows"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_note_id", name="uq_l2_cust_wf"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_note_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(128))
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    context: Mapped[Optional[str]] = mapped_column(String(64))
    event_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    sales_rep_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    active_workflows_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    workflow_history_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerCertCklist(Base):
    __tablename__ = "customer_cert_cklist"
    __table_args__ = (UniqueConstraint("customer_id", name="uq_l2_cust_cert_ck"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    has_customer_certifications: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_checklist_records: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    additional_certifications: Mapped[Optional[str]] = mapped_column(Text)
    certifications_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    checklist_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerBankDebit(Base):
    __tablename__ = "customer_bank_debit"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_bank_id", name="uq_l2_cust_bank_dr"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_bank_id: Mapped[str] = mapped_column(String(64), nullable=False)
    direct_debit_enabled: Mapped[Optional[bool]] = mapped_column(Boolean)
    bank_name: Mapped[Optional[str]] = mapped_column(String(255))
    acct_name: Mapped[Optional[str]] = mapped_column(String(255))
    acct_no_masked: Mapped[Optional[str]] = mapped_column(String(64))
    bank_code: Mapped[Optional[str]] = mapped_column(String(64))
    branch_name: Mapped[Optional[str]] = mapped_column(String(255))
    bic: Mapped[Optional[str]] = mapped_column(String(64))
    country: Mapped[Optional[str]] = mapped_column(String(64))
    dd_file_format_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    bank_type: Mapped[Optional[str]] = mapped_column(String(64))
    payment_file_format: Mapped[Optional[str]] = mapped_column(String(255))
    subsidiary: Mapped[Optional[str]] = mapped_column(String(255))
    bank_details_logs_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class CoreCustomerBankCredit(Base):
    __tablename__ = "customer_bank_credit"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_bank_id", name="uq_l2_cust_bank_cr"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_bank_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_refund_enabled: Mapped[Optional[bool]] = mapped_column(Boolean)
    email_address_notif: Mapped[Optional[str]] = mapped_column(String(255))
    bank_name: Mapped[Optional[str]] = mapped_column(String(255))
    acct_name: Mapped[Optional[str]] = mapped_column(String(255))
    acct_no_masked: Mapped[Optional[str]] = mapped_column(String(64))
    bank_code: Mapped[Optional[str]] = mapped_column(String(64))
    branch_name: Mapped[Optional[str]] = mapped_column(String(255))
    bic: Mapped[Optional[str]] = mapped_column(String(64))
    country: Mapped[Optional[str]] = mapped_column(String(64))
    custref_file_format_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    bank_type: Mapped[Optional[str]] = mapped_column(String(64))
    payment_file_format: Mapped[Optional[str]] = mapped_column(String(255))
    subsidiary: Mapped[Optional[str]] = mapped_column(String(255))
    bank_details_logs_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


# ==============================================================================
# LEVEL 3: Sub-Section Tables (Linked to Level 2 Related List Tables via FK)
# ==============================================================================
class CoreCustomerNote(Base):
    __tablename__ = "customer_notes"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_note_id", name="uq_l3_cust_note"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_note_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    note_text: Mapped[Optional[str]] = mapped_column(Text)
    note_date: Mapped[Optional[str]] = mapped_column(String(64))
    note_type_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    direction_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    author_id: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerMessage(Base):
    __tablename__ = "customer_messages"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_message_id", name="uq_l3_cust_msg"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_message_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[Optional[str]] = mapped_column(String(512))
    author_email: Mapped[Optional[str]] = mapped_column(String(255))
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255))
    message_date: Mapped[Optional[str]] = mapped_column(String(64))
    incoming: Mapped[Optional[str]] = mapped_column(String(8))
    message_type_id: Mapped[Optional[str]] = mapped_column(String(64))
    has_attachment: Mapped[Optional[bool]] = mapped_column(Boolean)
class CoreCustomerTransaction(Base):
    __tablename__ = "customer_transactions"
    __table_args__ = (
        UniqueConstraint("sales_id", "netsuite_transaction_id", name="uq_l3_cust_tx"),
        Index("idx_l3_cust_tx_date", "sales_id", "tran_date"),
        {"schema": "core"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_transaction_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tran_id_display: Mapped[Optional[str]] = mapped_column(String(64))
    tran_date: Mapped[Optional[str]] = mapped_column(String(32))
    tran_type: Mapped[Optional[str]] = mapped_column(String(32))
    foreign_total: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    status: Mapped[Optional[str]] = mapped_column(String(64))
    memo: Mapped[Optional[str]] = mapped_column(Text)
    is_vendor_tx: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerTransactionLine(Base):
    __tablename__ = "customer_transaction_lines"
    __table_args__ = (
        UniqueConstraint("transaction_id", "line_id", name="uq_l3_cust_tx_line"),
        {"schema": "core"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_transactions.id", ondelete="CASCADE"), nullable=False)
    line_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_id: Mapped[Optional[str]] = mapped_column(String(64))
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    net_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    accounting_line_type: Mapped[Optional[str]] = mapped_column(String(64))
    is_mainline: Mapped[Optional[bool]] = mapped_column(Boolean)
    is_taxline: Mapped[Optional[bool]] = mapped_column(Boolean)


class CoreCustomerClass(Base):
    __tablename__ = "customer_classes"
    __table_args__ = (UniqueConstraint("info_id", "netsuite_tran_id", "item_id", name="uq_l3_cust_class"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    info_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_info.id", ondelete="CASCADE"), nullable=False)
    netsuite_tran_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tran_id_display: Mapped[Optional[str]] = mapped_column(String(64))
    tran_date: Mapped[Optional[str]] = mapped_column(String(32))
    class_code: Mapped[Optional[str]] = mapped_column(String(64))
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    start_date: Mapped[Optional[str]] = mapped_column(String(32))
    end_date: Mapped[Optional[str]] = mapped_column(String(32))
    city: Mapped[Optional[str]] = mapped_column(String(128))
    state: Mapped[Optional[str]] = mapped_column(String(64))
    is_future: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_registered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerFinancialBalance(Base):
    __tablename__ = "customer_financial_balances"
    __table_args__ = (UniqueConstraint("financial_id", name="uq_l3_cust_fin_bal"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    balance_search: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    overdue_balance_search: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    deposit_balance_search: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    unbilled_orders_search: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    days_overdue: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerFinancialTaxPricing(Base):
    __tablename__ = "customer_financial_tax_pricing"
    __table_args__ = (UniqueConstraint("financial_id", name="uq_l3_cust_fin_tax"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    credit_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    credit_hold_override: Mapped[Optional[str]] = mapped_column(String(32))
    on_credit_hold: Mapped[Optional[str]] = mapped_column(String(32))
    terms_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    price_level_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    taxable: Mapped[Optional[bool]] = mapped_column(Boolean)
    tax_exempt: Mapped[Optional[str]] = mapped_column(String(32))
    tax_item_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    resale_number: Mapped[Optional[str]] = mapped_column(String(64))
    vat_reg_number: Mapped[Optional[str]] = mapped_column(String(64))


class CoreCustomerTeacherFinance(Base):
    __tablename__ = "customer_teacher_finance"
    __table_args__ = (UniqueConstraint("financial_id", name="uq_l3_cust_teacher_fin"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    teacher_finance_req: Mapped[Optional[str]] = mapped_column(String(255))
    teacher_pay_notes: Mapped[Optional[str]] = mapped_column(Text)
    teacher_vase_stones_notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerStaffTeaching(Base):
    __tablename__ = "customer_staff_teaching"
    __table_args__ = (UniqueConstraint("staff_qual_id", name="uq_l3_cust_staff_teach"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    levels_taught: Mapped[Optional[int]] = mapped_column(BigInteger)
    old_bi_classes_taught: Mapped[Optional[int]] = mapped_column(BigInteger)
    old_ui_classes_taught: Mapped[Optional[int]] = mapped_column(BigInteger)
    year_first_taught: Mapped[Optional[date]] = mapped_column(Date)
    can_teach_30: Mapped[Optional[bool]] = mapped_column(Boolean)


class CoreCustomerStaffCertDate(Base):
    __tablename__ = "customer_staff_cert_dates"
    __table_args__ = (UniqueConstraint("staff_qual_id", "cert_program", name="uq_l3_cust_staff_cert_dt"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    cert_program: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    expire_date: Mapped[Optional[date]] = mapped_column(Date)


class CoreCustomerStaffActivity(Base):
    __tablename__ = "customer_staff_activities"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_activity_id", name="uq_l3_cust_staff_act"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_activity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    role_type: Mapped[Optional[str]] = mapped_column(String(128))
    detail: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerRoleMapping(Base):
    __tablename__ = "customer_role_mappings"
    __table_args__ = (UniqueConstraint("qualification_id", "map_type", "target_id", name="uq_l3_cust_role_map"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    qualification_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_qualifications.id", ondelete="CASCADE"), nullable=False)
    map_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_label: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerMarketingPreference(Base):
    __tablename__ = "customer_marketing_preferences"
    __table_args__ = (UniqueConstraint("marketing_id", name="uq_l3_cust_mkt_pref"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    unsubscribed_email: Mapped[Optional[bool]] = mapped_column(Boolean)
    bad_email_address: Mapped[Optional[bool]] = mapped_column(Boolean)
    no_postal_promotions: Mapped[Optional[bool]] = mapped_column(Boolean)
    bi_opt_out_upledger_only: Mapped[Optional[bool]] = mapped_column(Boolean)
    ui_opt_out_barral_only: Mapped[Optional[bool]] = mapped_column(Boolean)
    holiday_card: Mapped[Optional[str]] = mapped_column(String(64))
    name_source: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerSubscription(Base):
    __tablename__ = "customer_subscriptions"
    __table_args__ = (UniqueConstraint("marketing_id", "subscription_id", name="uq_l3_cust_sub"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    subscription_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_modified_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerCampaign(Base):
    __tablename__ = "customer_campaigns"
    __table_args__ = (UniqueConstraint("marketing_id", "campaign_id", "campaign_event_id", name="uq_l3_cust_camp"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[str] = mapped_column(String(64), nullable=False)
    campaign_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    response: Mapped[Optional[str]] = mapped_column(String(128))
    date_sent: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    response_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerAffiliationContract(Base):
    __tablename__ = "customer_affiliation_contracts"
    __table_args__ = (UniqueConstraint("affiliation_id", "contract_type", name="uq_l3_cust_affil_contr"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    affiliation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_affiliations.id", ondelete="CASCADE"), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)


class CoreCustomerTranslationItem(Base):
    __tablename__ = "customer_translation_items"
    __table_args__ = (UniqueConstraint("translation_id", "netsuite_item_id", name="uq_l3_cust_trans_item"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    translation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_translations.id", ondelete="CASCADE"), nullable=False)
    netsuite_item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    country: Mapped[Optional[str]] = mapped_column(String(64))
    item_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    status_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    memo: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerCertification(Base):
    __tablename__ = "customer_certifications"
    __table_args__ = (UniqueConstraint("cert_cklist_id", "netsuite_cert_record_id", name="uq_l3_cust_cert"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cert_cklist_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_cert_cklist.id", ondelete="CASCADE"), nullable=False)
    netsuite_cert_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    cert_id: Mapped[Optional[str]] = mapped_column(String(64))
    cert_name: Mapped[Optional[str]] = mapped_column(String(255))
    cert_date: Mapped[Optional[date]] = mapped_column(Date)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerCertChecklist(Base):
    __tablename__ = "customer_cert_checklist"
    __table_args__ = (UniqueConstraint("cert_cklist_id", "netsuite_checklist_id", name="uq_l3_cust_cert_chk"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cert_cklist_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_cert_cklist.id", ondelete="CASCADE"), nullable=False)
    netsuite_checklist_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    cstd_applicant_data_form: Mapped[Optional[str]] = mapped_column(String(255))
    cstd_case_studies: Mapped[Optional[str]] = mapped_column(String(255))
    cstd_case_waiver: Mapped[Optional[str]] = mapped_column(String(255))
    cstd_objective_exam_results: Mapped[Optional[str]] = mapped_column(String(255))
    cstd_prac_examiner: Mapped[Optional[str]] = mapped_column(String(255))
    cstt_app_data_form: Mapped[Optional[str]] = mapped_column(String(255))
    cstt_objective_exam_results: Mapped[Optional[str]] = mapped_column(String(255))
    cstt_prac_exam_percentage: Mapped[Optional[str]] = mapped_column(String(64))
    vmcert_applicant_data_form: Mapped[Optional[str]] = mapped_column(String(255))
    cstt_essay_forwarded_to: Mapped[Optional[str]] = mapped_column(String(255))
    cstt_essay_results_student_email: Mapped[Optional[str]] = mapped_column(String(16))
    cstt_essay_results_date: Mapped[Optional[date]] = mapped_column(Date)
    cstt_essay_results: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4))
    cstd_essay_forwarded_to_date: Mapped[Optional[date]] = mapped_column(Date)
    cstd_essay_forwarded_to: Mapped[Optional[str]] = mapped_column(String(255))
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerPaymentInstrument(Base):
    __tablename__ = "customer_payment_instruments"
    __table_args__ = (UniqueConstraint("financial_id", "netsuite_instrument_id", name="uq_l3_cust_pay_inst"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    netsuite_instrument_id: Mapped[str] = mapped_column(String(64), nullable=False)
    instrument_type: Mapped[Optional[str]] = mapped_column(String(64))
    mask: Mapped[Optional[str]] = mapped_column(String(64))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# --- Sales Sub-Sections (Level 3) ---
class CoreCustomerSalesItem(Base):
    __tablename__ = "customer_sales_items"
    __table_args__ = (UniqueConstraint("sales_id", "item_id", name="uq_l3_cust_sales_item"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    last_purchase_date: Mapped[Optional[str]] = mapped_column(String(32))


class CoreCustomerEvent(Base):
    __tablename__ = "customer_events"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_event_id", name="uq_l3_cust_event"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerOpportunity(Base):
    __tablename__ = "customer_opportunities"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_opportunity_id", name="uq_l3_cust_opp"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_opportunity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    projected_total: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    probability: Mapped[Optional[Decimal]] = mapped_column(Numeric(7, 4))
    expected_close_date: Mapped[Optional[date]] = mapped_column(Date)


class CoreCustomerVoucher(Base):
    __tablename__ = "customer_vouchers"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_voucher_id", name="uq_l3_cust_voucher"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_voucher_id: Mapped[str] = mapped_column(String(64), nullable=False)
    voucher_code: Mapped[Optional[str]] = mapped_column(String(128))
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    issue_date: Mapped[Optional[date]] = mapped_column(Date)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(64))


class CoreCustomerUpsell(Base):
    __tablename__ = "customer_upsells"
    __table_args__ = (UniqueConstraint("sales_id", "item_id", name="uq_l3_cust_upsell"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4))
    correlation: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4))
    count: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerDateConflict(Base):
    __tablename__ = "customer_date_conflicts"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_conflict_id", name="uq_l3_cust_date_conflict"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_conflict_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    conflict_date: Mapped[Optional[date]] = mapped_column(Date)
    details: Mapped[Optional[str]] = mapped_column(Text)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerTask(Base):
    __tablename__ = "customer_tasks"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_task_id", name="uq_l3_cust_task"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    priority: Mapped[Optional[str]] = mapped_column(String(64))
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    completed_date: Mapped[Optional[date]] = mapped_column(Date)


class CoreCustomerCall(Base):
    __tablename__ = "customer_calls"
    __table_args__ = (UniqueConstraint("sales_id", "netsuite_call_id", name="uq_l3_cust_call"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sales_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_sales.id", ondelete="CASCADE"), nullable=False)
    netsuite_call_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(64))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    notes: Mapped[Optional[str]] = mapped_column(Text)


# --- General Sub-Sections (Level 3) ---
class CoreCustomerActivity(Base):
    __tablename__ = "customer_activities"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_activity_id", name="uq_l3_cust_activity"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_activity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    activity_type: Mapped[Optional[str]] = mapped_column(String(64))
    title: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    activity_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerSystemNote(Base):
    __tablename__ = "customer_system_notes"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_note_id", name="uq_l3_cust_sysnote"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_note_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(128))
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    context: Mapped[Optional[str]] = mapped_column(String(64))
    note_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    author_id: Mapped[Optional[int]] = mapped_column(BigInteger)


class CoreCustomerFile(Base):
    __tablename__ = "customer_files"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_file_id", name="uq_l3_cust_file"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_file_id: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[Optional[str]] = mapped_column(String(255))
    file_type: Mapped[Optional[str]] = mapped_column(String(64))
    folder_name: Mapped[Optional[str]] = mapped_column(String(255))
    file_size: Mapped[Optional[int]] = mapped_column(BigInteger)
    url: Mapped[Optional[str]] = mapped_column(String(512))
    created_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerBulkMerge(Base):
    __tablename__ = "customer_bulk_merges"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_merge_id", name="uq_l3_cust_bulk_merge"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_merge_id: Mapped[str] = mapped_column(String(64), nullable=False)
    merged_record_id: Mapped[Optional[str]] = mapped_column(String(64))
    merge_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerSubcustomer(Base):
    __tablename__ = "customer_subcustomers"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_subcustomer_id", name="uq_l3_cust_subcust"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_subcustomer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(255))
    company_name: Mapped[Optional[str]] = mapped_column(String(255))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))


class CoreCustomerTimeTracking(Base):
    __tablename__ = "customer_time_tracking"
    __table_args__ = (UniqueConstraint("general_id", "netsuite_time_id", name="uq_l3_cust_time"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    general_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_general.id", ondelete="CASCADE"), nullable=False)
    netsuite_time_id: Mapped[str] = mapped_column(String(64), nullable=False)
    employee_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    item_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2))
    tran_date: Mapped[Optional[date]] = mapped_column(Date)
    memo: Mapped[Optional[str]] = mapped_column(Text)
    is_billable: Mapped[Optional[bool]] = mapped_column(Boolean)


# --- Info Sub-Sections (Level 3) ---
class CoreCustomerCourseAvailable(Base):
    __tablename__ = "customer_courses_available"
    __table_args__ = (UniqueConstraint("info_id", "course_id", name="uq_l3_cust_course_avail"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    info_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_info.id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[str] = mapped_column(String(64), nullable=False)
    course_name: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerCourseProspect(Base):
    __tablename__ = "customer_courses_prospect"
    __table_args__ = (UniqueConstraint("info_id", "course_id", name="uq_l3_cust_course_prosp"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    info_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_info.id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[str] = mapped_column(String(64), nullable=False)
    course_name: Mapped[Optional[str]] = mapped_column(String(255))


# --- Financial Sub-Sections (Level 3) ---
class CoreCustomerGroupPricing(Base):
    __tablename__ = "customer_group_pricing"
    __table_args__ = (UniqueConstraint("financial_id", "group_id", name="uq_l3_cust_grp_price"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    group_id: Mapped[str] = mapped_column(String(64), nullable=False)
    group_name: Mapped[Optional[str]] = mapped_column(String(255))
    price_level_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    price_level_name: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerItemPricing(Base):
    __tablename__ = "customer_item_pricing"
    __table_args__ = (UniqueConstraint("financial_id", "item_id", name="uq_l3_cust_item_price"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    price_level_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    currency_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))


class CoreCustomerFortisInstrument(Base):
    __tablename__ = "customer_fortis_instruments"
    __table_args__ = (UniqueConstraint("financial_id", "netsuite_instrument_id", name="uq_l3_cust_fortis"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    financial_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_financials.id", ondelete="CASCADE"), nullable=False)
    netsuite_instrument_id: Mapped[str] = mapped_column(String(64), nullable=False)
    instrument_type: Mapped[Optional[str]] = mapped_column(String(64))
    account_masked: Mapped[Optional[str]] = mapped_column(String(64))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# --- Marketing Sub-Sections (Level 3) ---
class CoreCustomerMarketingKeyword(Base):
    __tablename__ = "customer_marketing_keywords"
    __table_args__ = (UniqueConstraint("marketing_id", "keyword", name="uq_l3_cust_mkt_kw"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    keyword: Mapped[str] = mapped_column(String(255), nullable=False)
    visit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    visits_count: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)


class CoreCustomerMarketingReferrer(Base):
    __tablename__ = "customer_marketing_referrers"
    __table_args__ = (UniqueConstraint("marketing_id", "referrer_url", name="uq_l3_cust_mkt_ref"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    referrer_url: Mapped[str] = mapped_column(String(512), nullable=False)
    visit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    visits_count: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)


class CoreCustomerOnlineForm(Base):
    __tablename__ = "customer_online_forms"
    __table_args__ = (UniqueConstraint("marketing_id", "form_id", name="uq_l3_cust_online_form"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    form_id: Mapped[str] = mapped_column(String(64), nullable=False)
    form_name: Mapped[Optional[str]] = mapped_column(String(255))
    submitted_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerPageHit(Base):
    __tablename__ = "customer_page_hits"
    __table_args__ = (UniqueConstraint("marketing_id", "page_url", name="uq_l3_cust_page_hit"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    page_url: Mapped[str] = mapped_column(String(512), nullable=False)
    hit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    hits_count: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)


class CoreCustomerHostedPageHit(Base):
    __tablename__ = "customer_hosted_page_hits"
    __table_args__ = (UniqueConstraint("marketing_id", "page_name", name="uq_l3_cust_hosted_hit"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    page_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    hits_count: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)


class CoreCustomerCartContent(Base):
    __tablename__ = "customer_cart_contents"
    __table_args__ = (UniqueConstraint("marketing_id", "item_id", name="uq_l3_cust_cart"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))


class CoreCustomerClickStream(Base):
    __tablename__ = "customer_click_streams"
    __table_args__ = ({"schema": "core"},)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    clickstream_data: Mapped[Optional[str]] = mapped_column(Text)
    visit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerItemOrder(Base):
    __tablename__ = "customer_item_orders"
    __table_args__ = (UniqueConstraint("marketing_id", "item_id", name="uq_l3_cust_item_order"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    marketing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_marketing.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[Optional[str]] = mapped_column(String(255))
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    last_order_date: Mapped[Optional[str]] = mapped_column(String(32))


# --- Workflow Sub-Sections (Level 3) ---
class CoreCustomerActiveWorkflow(Base):
    __tablename__ = "customer_active_workflows"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_workflow_id", name="uq_l3_cust_active_wf"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_workflow_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workflow_name: Mapped[Optional[str]] = mapped_column(String(255))
    current_state: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    date_entered: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_entered_state: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    options: Mapped[Optional[str]] = mapped_column(String(255))


class CoreCustomerWorkflowHistory(Base):
    __tablename__ = "customer_workflow_history"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_history_id", name="uq_l3_cust_wf_hist"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    netsuite_history_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workflow_name: Mapped[Optional[str]] = mapped_column(String(255))
    state_name: Mapped[Optional[str]] = mapped_column(String(255))
    action_name: Mapped[Optional[str]] = mapped_column(String(255))
    log_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_entered_state: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    date_exited_state: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    options: Mapped[Optional[str]] = mapped_column(String(255))
    notes: Mapped[Optional[str]] = mapped_column(Text)


# --- Staff Qual Sub-Sections (Level 3) ---
class CoreCustomerTaCertification(Base):
    __tablename__ = "customer_ta_certifications"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_record_id", name="uq_l3_cust_ta_cert"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    curriculum: Mapped[Optional[str]] = mapped_column(String(255))
    cert_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(64))
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CoreCustomerDemo(Base):
    __tablename__ = "customer_demos"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_record_id", name="uq_l3_cust_demo"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    demo_type: Mapped[Optional[str]] = mapped_column(String(255))
    demo_date: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerTxCertified(Base):
    __tablename__ = "customer_tx_certified"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_record_id", name="uq_l3_cust_tx_cert"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    cert_name: Mapped[Optional[str]] = mapped_column(String(255))
    cert_date: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerPersonal(Base):
    __tablename__ = "customer_personal_records"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_record_id", name="uq_l3_cust_personal"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    details: Mapped[Optional[str]] = mapped_column(Text)


class CoreCustomerStudyGroupInfo(Base):
    __tablename__ = "customer_study_group_info"
    __table_args__ = (UniqueConstraint("staff_qual_id", "netsuite_sg_id", name="uq_l3_cust_sg_info"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_qual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_staff_qualifications.id", ondelete="CASCADE"), nullable=False)
    netsuite_sg_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    curriculum_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    curriculum: Mapped[Optional[str]] = mapped_column(String(255))
    practice_group: Mapped[Optional[bool]] = mapped_column(Boolean)
    city: Mapped[Optional[str]] = mapped_column(String(128))
    state_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    country_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    is_virtual: Mapped[Optional[bool]] = mapped_column(Boolean)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# --- Custom Sub-Sections (Level 3) ---
class CoreCustomerMerchantEAsyncNotification(Base):
    __tablename__ = "customer_merchante_async_notifications"
    __table_args__ = (UniqueConstraint("custom_id", "netsuite_record_id", name="uq_l3_cust_me_async"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    custom_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_custom_fields.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    process_type: Mapped[Optional[str]] = mapped_column(String(64))
    created_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CoreCustomerFortisOnboarding(Base):
    __tablename__ = "customer_fortis_onboarding"
    __table_args__ = (UniqueConstraint("custom_id", "netsuite_record_id", name="uq_l3_cust_fortis_onb"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    custom_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_custom_fields.id", ondelete="CASCADE"), nullable=False)
    netsuite_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[Optional[str]] = mapped_column(String(64))
    created_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


# --- Bank Debit Logs Sub-Section (Level 3) ---
class CoreCustomerBankDebitLog(Base):
    __tablename__ = "customer_bank_debit_logs"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_log_id", name="uq_l3_cust_bank_dr_log"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    bank_debit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_bank_debit.id", ondelete="CASCADE"))
    netsuite_log_id: Mapped[str] = mapped_column(String(64), nullable=False)
    log_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    user_name: Mapped[Optional[str]] = mapped_column(String(255))
    title: Mapped[Optional[str]] = mapped_column(String(255))
    details: Mapped[Optional[str]] = mapped_column(Text)


# --- Bank Credit Logs Sub-Section (Level 3) ---
class CoreCustomerBankCreditLog(Base):
    __tablename__ = "customer_bank_credit_logs"
    __table_args__ = (UniqueConstraint("customer_id", "netsuite_log_id", name="uq_l3_cust_bank_cr_log"), {"schema": "core"})

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customers.id", ondelete="CASCADE"), nullable=False)
    bank_credit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("core.customer_bank_credit.id", ondelete="CASCADE"))
    netsuite_log_id: Mapped[str] = mapped_column(String(64), nullable=False)
    log_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    user_name: Mapped[Optional[str]] = mapped_column(String(255))
    title: Mapped[Optional[str]] = mapped_column(String(255))
    details: Mapped[Optional[str]] = mapped_column(Text)


# ==============================================================================
# 4. SCHEMA: integration
# ==============================================================================
class MigrationRun(Base):
    __tablename__ = "migration_runs"
    __table_args__ = ({"schema": "integration"},)

    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_type: Mapped[str] = mapped_column(String(32), nullable=False)  # INITIAL, INCREMENTAL, RECONCILE
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="RUNNING")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    records_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_loaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reconciliation_summary: Mapped[Optional[dict]] = mapped_column(JSONB)


class SyncCheckpoint(Base):
    __tablename__ = "sync_checkpoints"
    __table_args__ = (
        UniqueConstraint("source_system", "entity_type", "checkpoint_type", name="uq_sync_checkpoint"),
        {"schema": "integration"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(32), nullable=False, default="netsuite")
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    checkpoint_type: Mapped[str] = mapped_column(String(32), nullable=False)  # MODIFIED_AT, DELETED_AT, KEYSET_ID
    last_watermark_ts: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_source_id: Mapped[Optional[str]] = mapped_column(String(64))
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class EntityMapping(Base):
    __tablename__ = "entity_mappings"
    __table_args__ = (
        UniqueConstraint("entity_type", "netsuite_id", "crm_system", name="uq_entity_mapping_ns_crm"),
        Index("idx_entity_mapping_core_id", "core_id"),
        {"schema": "integration"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    netsuite_id: Mapped[str] = mapped_column(String(64), nullable=False)
    core_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    crm_system: Mapped[str] = mapped_column(String(32), nullable=False, default="zoho_crm")
    crm_record_id: Mapped[Optional[str]] = mapped_column(String(128))
    last_synced_hash: Mapped[Optional[str]] = mapped_column(CHAR(64))
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class CrmDeliveryStatus(Base):
    __tablename__ = "crm_delivery_status"
    __table_args__ = (
        Index("idx_crm_delivery_state", "status", "next_retry_at"),
        {"schema": "integration"},
    )

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    core_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_http_status: Mapped[Optional[int]] = mapped_column(Integer)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DlqEvent(Base):
    __tablename__ = "dlq_events"
    __table_args__ = (
        Index("idx_dlq_unresolved", "resolved_at", "entity_type"),
        {"schema": "integration"},
    )

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    core_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    error_category: Mapped[str] = mapped_column(String(32), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[Optional[str]] = mapped_column(String(128))


# ==============================================================================
# 5. SCHEMA: cdc (Transactional Outbox for Logical Decoding)
# ==============================================================================
class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        Index("idx_outbox_created", "created_at"),
        {"schema": "cdc"},
    )

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    netsuite_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(16), nullable=False)  # UPSERT, DELETE
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    payload_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ==============================================================================
# 6. SCHEMA: audit
# ==============================================================================
class AuditErrorLog(Base):
    __tablename__ = "error_logs"
    __table_args__ = (
        Index("idx_audit_err_run", "run_id", "stage"),
        {"schema": "audit"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_record_id: Mapped[Optional[str]] = mapped_column(String(64))
    event_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    stage: Mapped[str] = mapped_column(String(32), nullable=False)  # EXTRACT, TRANSFORM, LOAD, CRM_SYNC
    error_category: Mapped[str] = mapped_column(String(32), nullable=False)
    error_detail: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ReconciliationReport(Base):
    __tablename__ = "reconciliation_reports"
    __table_args__ = ({"schema": "audit"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_count: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_count: Mapped[int] = mapped_column(Integer, nullable=False)
    core_count: Mapped[int] = mapped_column(Integer, nullable=False)
    crm_delivered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discrepancy_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    financial_totals: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
