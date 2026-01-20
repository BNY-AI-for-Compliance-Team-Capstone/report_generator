from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import uuid4


@dataclass
class CTRHeader:
    correct_amend_prior: bool = False
    multiple_persons: bool = False
    multiple_transactions: bool = False


@dataclass
class CTRPerson:
    role: str = "on_own_behalf"  # on_own_behalf, conducting_for_another, on_whose_behalf
    person_type: str = "individual"  # individual, entity
    last_or_entity_name: str = ""
    first_name: str = ""
    middle_name: str = ""
    dba_name: str = ""
    identifier_type: str = "ssn"  # ssn, ein, unknown
    identifier_value: str = ""
    address_street: str = ""
    address_city: str = ""
    address_state: str = ""
    address_zip: str = ""
    address_country: str = ""
    date_of_birth: str = ""  # ISO date string YYYY-MM-DD for individuals
    occupation_business: str = ""
    identification_method: str = ""
    is_identification_unknown: bool = False
    account_numbers: List[str] = field(default_factory=list)
    is_multiple_transactions_for_person: bool = False
    cash_in_amount: Optional[float] = None
    cash_out_amount: Optional[float] = None


@dataclass
class CTRPartII:
    business_day_date: str = ""  # YYYY-MM-DD
    cash_in_total: Optional[float] = None
    cash_out_total: Optional[float] = None
    tx_deposit: bool = False
    tx_withdrawal: bool = False
    tx_exchange: bool = False
    tx_wire: bool = False
    tx_monetary_instruments: bool = False
    foreign_currency_amount: Optional[float] = None
    foreign_currency_country: str = ""


@dataclass
class CTRPartIII:
    institution_name: str = ""
    branch_address_street: str = ""
    branch_address_city: str = ""
    branch_address_state: str = ""
    branch_address_zip: str = ""
    branch_address_country: str = ""
    ein: str = ""
    routing_micr: str = ""
    regulator_rssd: str = ""
    contact_office_name: str = ""
    contact_phone: str = ""
    approving_official_name: str = ""
    approving_official_title: str = ""
    filing_date: str = ""  # YYYY-MM-DD
    preparer_name: str = ""


@dataclass
class CTRDraft:
    header: CTRHeader = field(default_factory=CTRHeader)
    persons: List[CTRPerson] = field(default_factory=lambda: [CTRPerson()])
    part_ii: CTRPartII = field(default_factory=CTRPartII)
    part_iii: CTRPartIII = field(default_factory=CTRPartIII)
    is_amendment: bool = False
    amends_report_id: Optional[str] = None
    amendment_reason: str = ""

    def to_raw_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CTRFiledReport:
    filed_report_id: str
    filed_at: datetime
    filing_name: str
    transaction_date: str
    cash_in_total: float
    cash_out_total: float
    is_amendment: bool
    amends_report_id: Optional[str]
    status_timeline: List[Dict[str, Any]]
    raw_input: Dict[str, Any]
    normalized: Dict[str, Any]
    validation_report: Dict[str, Any]

    @property
    def metadata(self) -> Dict[str, Any]:
        return {
            "filed_report_id": self.filed_report_id,
            "filed_at": self.filed_at.isoformat(),
            "is_amendment": self.is_amendment,
            "amends_report_id": self.amends_report_id,
        }

    def combined_json(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata,
            "raw_input": self.raw_input,
            "normalized": self.normalized,
            "validation_report": self.validation_report,
        }


def new_filed_report_id() -> str:
    return str(uuid4())

