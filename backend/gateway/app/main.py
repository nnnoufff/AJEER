"""Gateway service — Member 4. Routes are ready; implement the modules they call.

In mock mode every route returns its fixture from contracts/fixtures/gateway/ (search from decision/).
"""

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import FastAPI, File, Form, Header, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ajeer_contracts.common import Car, CarCategory, CarStatus, InsuranceType, View
from ajeer_contracts.policy import PolicyTerms, UploadPolicyResponse
from ajeer_contracts.vision import InspectResponse
from ajeer_contracts.decision import CarSearchResponse, SearchFilters
from ajeer_contracts.gateway import (
    BookingRequest,
    CarMaintenance,
    CarsResponse,
    CarStatusRequest,
    ChatRequest,
    ChatResponse,
    CompaniesResponse,
    DepositSuggestion,
    DisputeRequest,
    Extension,
    ExtensionRequest,
    ExtensionsResponse,
    ExtensionStatus,
    LoginRequest,
    LoginResponse,
    MaintenanceResponse,
    OfficeCancelRequest,
    OfficeDashboard,
    Payment,
    PaymentRequest,
    PaymentStatus,
    PhotoRecord,
    PhotoStage,
    PhotoStatus,
    PickupRequest,
    RenterReputation,
    Rental,
    RentalsResponse,
    RentalStatus,
    ReportStatus,
    ReturnReport,
    ReturnRequest,
    ReviewDamageRequest,
    Role,
    ServiceRecordRequest,
    SignupRequest,
)
from ajeer_contracts.mock import load_fixture

from app import auth, clients, db, deposit, extensions, maintenance, payments, reports, reputation, storage
from app.agent import agent, tools
from app.clients import ServiceError
from app.terms import office_terms as policy_terms
from app.terms import terms_with_source
from app.config import settings
from app.search import marketplace_search
from app.lifecycle import InvalidTransition
from app.models import PaymentRow, ReturnReportRow

# "Authorization: Bearer <token>" from POST /auth/login. Mock mode ignores it.
Auth = Annotated[str | None, Header()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.mock:
        db.init_db()  # create missing tables; seed the example offices on an empty database
    yield


app = FastAPI(title="AJEER Gateway", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins or ["*"], allow_methods=["*"], allow_headers=["*"])


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": {"code": code, "message": message}})


@app.exception_handler(db.NotFound)
def _not_found(_: Request, e: db.NotFound):
    return _error(404, e.code, str(e))


@app.exception_handler(db.Conflict)
def _conflict(_: Request, e: db.Conflict):
    return _error(409, e.code, str(e))


@app.exception_handler(InvalidTransition)
def _invalid_transition(_: Request, e: InvalidTransition):
    return _error(409, "invalid_transition", str(e))


@app.exception_handler(auth.AuthError)
def _auth_error(_: Request, e: auth.AuthError):
    return _error(e.status, e.code, str(e))


@app.exception_handler(ServiceError)
def _service_error(_: Request, e: ServiceError):
    return _error(502, f"{e.service}_{e.code}", str(e))


def _rental(status: RentalStatus, **extra) -> dict:
    return {**load_fixture("gateway/rental.json"), "status": status.value, **extra}


def _report(status: ReportStatus, **extra) -> dict:
    return {**load_fixture("gateway/return_report.json"), "status": status.value, **extra}


def _login(role: Role) -> dict:
    return load_fixture("gateway/login_office.json" if role is Role.office else "gateway/login.json")


# ---------- who may do what (real mode) ----------

def _party(authorization: str | None, rental_id: str) -> tuple[auth.User, Rental]:
    """The rental's renter or its office."""
    r = db.get_rental(rental_id)
    return auth.require_party(authorization, r.renter_id, r.company_id), r


def _renter_of(authorization: str | None, rental_id: str) -> auth.User:
    user, r = _party(authorization, rental_id)
    if user.role is not Role.renter:
        raise auth.AuthError(403, "wrong_role", "only the renter can do this")
    return user


def _office_of(authorization: str | None, rental_id: str) -> auth.User:
    return auth.require_office_of(authorization, db.get_rental(rental_id).company_id)


def _report_rental(report_id: str) -> str:
    with db.session() as s:
        return db._get(s, ReturnReportRow, report_id, "report").rental_id


@app.get("/health")
def health():
    return {"service": "gateway", "mock": settings.mock}


# ---------- Accounts ----------

@app.post("/auth/signup", response_model=LoginResponse)
def signup(req: SignupRequest):
    if settings.mock:
        return {**_login(req.role), "name": req.name}
    return auth.signup(req)


@app.post("/auth/login", response_model=LoginResponse)
def login(req: LoginRequest):
    if settings.mock:
        return _login(req.role)
    return auth.login(req)


# ---------- Offices and cars ----------

@app.get("/companies", response_model=CompaniesResponse)
def list_companies():
    if settings.mock:
        return load_fixture("gateway/companies.json")
    return CompaniesResponse(companies=db.list_companies())


@app.get("/companies/{company_id}/cars", response_model=CarsResponse)
def company_cars(company_id: str):
    if settings.mock:
        return load_fixture("gateway/cars.json")
    return CarsResponse(cars=db.company_cars(company_id))


@app.get("/companies/{company_id}/terms", response_model=PolicyTerms)
def company_terms(company_id: str):
    """The office's terms (policy service), for the car page and checkout: insurance, deductible, fuel, km.
    The browser reads them here: the policy service is not reachable from the internet."""
    if settings.mock:
        return load_fixture(f"policy/terms/{company_id}.json" if company_id in ("CO-01", "CO-02", "CO-03") else "policy/terms/CO-01.json")
    return policy_terms(company_id)


class OfficeTermsForm(BaseModel):
    """Gateway-only body (not in contracts yet): the terms an office enters itself, without a policy document."""
    insurance_type: InsuranceType
    deductible_sar: float | None = Field(default=None, ge=0, le=100000)
    min_driver_age: int | None = Field(default=None, ge=18, le=80)


@app.get("/companies/{company_id}/terms/form")
def get_terms_form(company_id: str, authorization: Auth = None):
    """Office: what it entered in its terms form (null fields = not entered), and where its terms come from now."""
    if settings.mock:
        return {"form": None, "source": "tga"}
    auth.require_office_of(authorization, company_id)
    return {"form": db.office_form(company_id), "source": terms_with_source(company_id)[1]}


@app.put("/companies/{company_id}/terms/form", response_model=PolicyTerms)
def save_terms_form(company_id: str, req: OfficeTermsForm, authorization: Auth = None):
    """Office: save its insurance type, deductible and minimum driver age. New bookings use them from now on;
    a booking already made keeps the insurance it was booked under."""
    if settings.mock:
        return load_fixture("policy/terms/CO-01.json")
    user = auth.require_office_of(authorization, company_id)
    db.save_office_form(company_id, req.insurance_type, req.deductible_sar, req.min_driver_age, user.user_id)
    return policy_terms(company_id)


@app.post("/companies/{company_id}/cars", response_model=Car)
def add_car(company_id: str, car: Car, authorization: Auth = None):
    if settings.mock:
        return car
    auth.require_office_of(authorization, company_id)
    return db.add_car(company_id, car)


@app.post("/companies/{company_id}/policy", response_model=UploadPolicyResponse)
async def upload_company_policy(company_id: str, file: UploadFile = File(...), authorization: Auth = None):
    """Office: upload its policy document (PDF, image or text). The policy service reads it and the new terms are
    what AJEER charges by from now on. The policy service is internal: the browser reaches it only through here."""
    if settings.mock:
        return load_fixture("policy/upload.json")
    auth.require_office_of(authorization, company_id)
    try:
        return clients.policy_upload(company_id, file.filename or "policy", await file.read(), file.content_type)
    except ServiceError as e:
        if 400 <= e.status < 500:  # the document's problem (unreadable, no insurance type...): the office can fix it
            return _error(e.status, e.code, str(e))
        raise


@app.post("/cars/{car_id}/status", response_model=Car)
def set_car_status(car_id: str, req: CarStatusRequest, authorization: Auth = None):
    if settings.mock:
        cars = load_fixture("gateway/cars.json")["cars"]
        car = next((c for c in cars if c["car_id"] == car_id), cars[0])
        return {**car, "status": req.status.value}
    car = db.get_car(car_id)
    auth.require_office_of(authorization, car.company_id)
    # The office sets available / maintenance only. Rented and awaiting review come from bookings and reports:
    # seen in testing, a car set to awaiting_review by hand stayed hidden from renters with no report to clear it.
    if req.status not in (CarStatus.available, CarStatus.maintenance):
        return _error(409, "status_not_manual", "rented and awaiting review are set by the bookings and reports")
    if car.status in (CarStatus.rented, CarStatus.awaiting_review):
        return _error(409, "car_in_use", f"the car is {car.status.value}: it changes when the rental or report moves")
    return db.set_car_status(car_id, req.status)


@app.get("/cars/search", response_model=CarSearchResponse)
def search_cars(
    start_at: datetime,
    end_at: datetime,
    city: str | None = None,
    category: CarCategory | None = None,
    max_daily_rate_sar: float | None = None,
):
    """Marketplace search across offices. Ranking and budget logic: decision /search (Member 3)."""
    if settings.mock:
        return load_fixture("decision/search.json")
    return marketplace_search(SearchFilters(start_at=start_at, end_at=end_at, city=city, category=category,
                                            max_daily_rate_sar=max_daily_rate_sar))


# ---------- Rentals (bookings) ----------

@app.post("/rentals", response_model=Rental)
def create_rental(req: BookingRequest, authorization: Auth = None):
    """Renter books -> requested. The renter then pays (POST /payments, purpose booking)."""
    if settings.mock:
        return _rental(RentalStatus.requested, tajeer_contract_no=None)
    renter = auth.require_role(authorization, Role.renter)
    # The contract keeps the insurance type of the office's policy at booking time.
    try:
        terms = policy_terms(db.get_car(req.car_id).company_id)
    except ServiceError as e:
        if e.code != "policy_not_found":
            raise
        raise db.Conflict("policy_missing", "this office has not uploaded its policy yet, so it cannot take bookings") from e
    return db.create_rental(renter_id=renter.user_id, req=req, insurance_type=terms.insurance_type)


@app.get("/rentals/{rental_id}", response_model=Rental)
def get_rental(rental_id: str, authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/rental.json")
    return _party(authorization, rental_id)[1]


@app.get("/me/rentals", response_model=RentalsResponse)
def my_rentals(authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/rentals.json")
    return RentalsResponse(rentals=db.renter_rentals(auth.require_role(authorization, Role.renter).user_id))


@app.get("/companies/{company_id}/rentals", response_model=RentalsResponse)
def company_rentals(company_id: str, status: RentalStatus | None = None, authorization: Auth = None):
    if settings.mock:
        rentals = load_fixture("gateway/rentals.json")["rentals"]
        return {"rentals": [r for r in rentals if status is None or r["status"] == status.value]}
    auth.require_office_of(authorization, company_id)
    return RentalsResponse(rentals=db.company_rentals(company_id, status))


@app.get("/companies/{company_id}/renters/{renter_id}/reputation", response_model=RenterReputation)
def renter_reputation(company_id: str, renter_id: str, authorization: Auth = None):
    """What the office sees about a renter who booked with it: facts counted over all their completed rentals."""
    if settings.mock:
        return load_fixture("gateway/reputation.json")
    auth.require_office_of(authorization, company_id)
    if not reputation.has_booked_with(renter_id, company_id):
        raise db.NotFound("renter", renter_id)
    return reputation.renter_reputation(renter_id)


@app.get("/companies/{company_id}/rentals/{rental_id}/deposit", response_model=DepositSuggestion)
def deposit_suggestion(company_id: str, rental_id: str, authorization: Auth = None):
    """A suggested security deposit for a booking of this office: car class base, moved by the renter's reputation."""
    if settings.mock:
        return load_fixture("gateway/deposit.json")
    auth.require_office_of(authorization, company_id)
    if db.get_rental(rental_id).company_id != company_id:
        raise db.NotFound("rental", rental_id)
    return deposit.for_rental(rental_id)


@app.get("/companies/{company_id}/maintenance", response_model=MaintenanceResponse)
def fleet_maintenance(company_id: str, authorization: Auth = None):
    """When each car's oil change falls due at its daily use, and which upcoming booking they would hit."""
    if settings.mock:
        return load_fixture("gateway/maintenance.json")
    auth.require_office_of(authorization, company_id)
    return maintenance.fleet(company_id)


@app.post("/cars/{car_id}/service", response_model=CarMaintenance)
def record_service(car_id: str, req: ServiceRecordRequest, authorization: Auth = None):
    """The office records the odometer at the last service of one item (oil)."""
    if settings.mock:
        return load_fixture("gateway/maintenance.json")["cars"][0]
    auth.require_office_of(authorization, db.get_car(car_id).company_id)
    maintenance.record_service(car_id, req.item, req.odometer_km)
    return maintenance.one(car_id)


@app.get("/companies/{company_id}/dashboard", response_model=OfficeDashboard)
def dashboard(company_id: str, authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/dashboard.json")
    auth.require_office_of(authorization, company_id)
    return db.dashboard(company_id, datetime.now())


@app.get("/companies/{company_id}/income")
def income(company_id: str, authorization: Auth = None):
    """This month's payments (Riyadh month), the one figure the dashboard and the office agent both show."""
    if settings.mock:
        return {"since": None, "bookings_paid_sar": 0, "extensions_paid_sar": 0, "return_reports_paid_sar": 0,
                "refunded_sar": 0, "total_paid_sar": 0, "payments": 0}
    auth.require_office_of(authorization, company_id)
    return db.company_income(company_id, tools.month_start())


@app.post("/rentals/{rental_id}/accept", response_model=Rental)
def accept_rental(rental_id: str, authorization: Auth = None):
    """Office accepts -> contracted (Tajeer contract, mocked)."""
    if settings.mock:
        return _rental(RentalStatus.contracted)
    _office_of(authorization, rental_id)
    return db.accept_rental(rental_id)


@app.post("/rentals/{rental_id}/reject", response_model=Rental)
def reject_rental(rental_id: str, authorization: Auth = None):
    """Office rejects -> rejected (booking payment refunded)."""
    if settings.mock:
        return _rental(RentalStatus.rejected, tajeer_contract_no=None)
    _office_of(authorization, rental_id)
    return db.reject_rental(rental_id)


@app.post("/rentals/{rental_id}/cancel", response_model=Rental)
def cancel_rental(rental_id: str, authorization: Auth = None):
    """Renter cancels before the office accepted -> cancelled (booking payment refunded)."""
    if settings.mock:
        return _rental(RentalStatus.cancelled, tajeer_contract_no=None)
    _renter_of(authorization, rental_id)
    return db.cancel_rental(rental_id)


@app.post("/rentals/{rental_id}/office-cancel", response_model=Rental)
def office_cancel(rental_id: str, req: OfficeCancelRequest, authorization: Auth = None):
    """Office cancels an accepted booking before pickup -> cancelled, booking payment refunded, Tajeer closed."""
    if settings.mock:
        return _rental(RentalStatus.cancelled)
    office = _office_of(authorization, rental_id)
    return db.office_cancel_rental(rental_id, office.user_id, req.reason)


# ---------- Extensions (TGA 4801 Art. 34) ----------

def _mock_extension(status: ExtensionStatus = ExtensionStatus.pending) -> dict:
    return {**load_fixture("gateway/extension.json"), "status": status.value}


@app.post("/rentals/{rental_id}/extensions", response_model=Extension)
def request_extension(rental_id: str, req: ExtensionRequest, authorization: Auth = None):
    """Renter asks for more days: fee from decision /fees, test payment, waits for the office."""
    if settings.mock:
        return _mock_extension()
    renter = _renter_of(authorization, rental_id)
    return extensions.request(rental_id, renter.user_id, req.days)


@app.get("/rentals/{rental_id}/extensions", response_model=ExtensionsResponse)
def list_extensions(rental_id: str, authorization: Auth = None):
    if settings.mock:
        return {"extensions": [_mock_extension()]}
    _party(authorization, rental_id)
    return ExtensionsResponse(extensions=extensions.for_rental(rental_id))


@app.post("/extensions/{extension_id}/approve", response_model=Extension)
def approve_extension(extension_id: str, authorization: Auth = None):
    if settings.mock:
        return _mock_extension(ExtensionStatus.approved)
    office = _office_of(authorization, extensions.rental_of(extension_id))
    return extensions.approve(extension_id, office.user_id)


@app.post("/extensions/{extension_id}/reject", response_model=Extension)
def reject_extension(extension_id: str, authorization: Auth = None):
    if settings.mock:
        return _mock_extension(ExtensionStatus.rejected)
    office = _office_of(authorization, extensions.rental_of(extension_id))
    return extensions.reject(extension_id, office.user_id)


@app.post("/extensions/{extension_id}/cancel", response_model=Extension)
def cancel_extension(extension_id: str, authorization: Auth = None):
    if settings.mock:
        return _mock_extension(ExtensionStatus.cancelled)
    renter = _renter_of(authorization, extensions.rental_of(extension_id))
    return extensions.cancel(extension_id, renter.user_id)


@app.get("/me/licence")
def my_licence(authorization: Auth = None):
    """The renter's stored licence expiry (asked once at checkout, TGA 4801 Art. 47)."""
    if settings.mock:
        return {"licence_expiry": "2029-12-31"}
    renter = auth.require_role(authorization, Role.renter)
    return {"licence_expiry": db.renter_licence(renter.user_id)}


@app.post("/cars/{car_id}/photos", response_model=Car)
async def add_car_photo(car_id: str, photo: UploadFile = File(...), authorization: Auth = None):
    """Office adds a photo of one of its cars (shown on the car's page and in search)."""
    if settings.mock:
        return load_fixture("gateway/cars.json")["cars"][0]
    auth.require_office_of(authorization, db.get_car(car_id).company_id)
    storage.save_car_photo(car_id, await photo.read())
    return db.get_car(car_id)


@app.post("/cars/{car_id}/photos/remove", response_model=Car)
def remove_car_photo(car_id: str, url: str = Form(...), authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/cars.json")["cars"][0]
    auth.require_office_of(authorization, db.get_car(car_id).company_id)
    storage.remove_car_photo(car_id, url)
    return db.get_car(car_id)


@app.post("/rentals/{rental_id}/pickup/acknowledge", response_model=Rental)
def acknowledge_pickup(rental_id: str, req: PickupRequest, authorization: Auth = None):
    """Renter acknowledged the pickup report, with the odometer and fuel at pickup -> active."""
    if settings.mock:
        return _rental(RentalStatus.active, pickup_odometer_km=req.odometer_km, pickup_fuel_eighths=req.fuel_eighths)
    _renter_of(authorization, rental_id)
    return db.acknowledge_pickup(rental_id, req)


@app.post("/rentals/{rental_id}/photos", response_model=PhotoRecord)
async def upload_photo(
    rental_id: str,
    stage: PhotoStage = Form(...),
    view: View = Form(...),
    taken_at: datetime = Form(...),
    lat: float | None = Form(None),  # optional: the location is not required to photograph the car
    lng: float | None = Form(None),
    device_id: str = Form(...),
    photo: UploadFile = File(...),
    authorization: Auth = None,
):
    if settings.mock:
        return load_fixture("gateway/photo.json")
    _party(authorization, rental_id)  # the renter takes the photos; the office may too
    return storage.lock_photo(rental_id, stage, view, await photo.read(), taken_at, lat, lng, device_id)


@app.post("/rentals/{rental_id}/photos/{stage}/{view}/inspect", response_model=InspectResponse)
def inspect_photo(rental_id: str, stage: PhotoStage, view: View, authorization: Auth = None):
    """Damage check of the stored photo of one view (vision /inspect). The page never sends a photo to vision itself:
    only a photo locked here is inspected, after its hash is checked."""
    if settings.mock:
        return InspectResponse(rental_id=rental_id, view=view, damages=[])
    _party(authorization, rental_id)
    photo = storage.latest_photos(rental_id, stage).get(view)
    if photo is None:
        raise db.NotFound("photo", f"{stage.value}/{view.value}")
    if storage.verify_photo(photo.photo_id) is PhotoStatus.tampered:
        raise db.Conflict("photo_tampered", "the stored photo failed its hash check")
    return clients.vision_inspect(rental_id, view, storage.local_file(photo.url).read_bytes())


@app.post("/rentals/{rental_id}/return", response_model=Rental)
def submit_return(rental_id: str, req: ReturnRequest, authorization: Auth = None):
    """Renter finished the 8 return photos and entered odometer and fuel. Status stays active."""
    if settings.mock:
        return _rental(RentalStatus.active, odometer_km=req.odometer_km, fuel_eighths=req.fuel_eighths)
    _renter_of(authorization, rental_id)
    return db.save_return_readings(rental_id, req)


@app.post("/rentals/{rental_id}/receive", response_model=ReturnReport)
def receive_car(rental_id: str, authorization: Auth = None):
    """Office: "استلمت السيارة" -> rental returned, report built (awaiting_office_review)."""
    if settings.mock:
        return load_fixture("gateway/return_report.json")
    return reports.create_on_receive(rental_id, office_user_id=_office_of(authorization, rental_id).user_id)


@app.get("/data/photos/{path:path}")
def photo_file(path: str):
    """A stored photo, by the url in PhotoRecord and Damage.photo_before / photo_after. Read-only.
    Not behind the token yet: <img> tags cannot send it (MVP; photo ids are not guessable from the report alone)."""
    try:
        file = storage.local_file(storage.URL_PREFIX + path)
    except ValueError:
        file = None
    if file is None or not file.is_file():
        return _error(404, "photo_not_found", f"photo {path} not found")
    return FileResponse(file, headers={"Cache-Control": "private, max-age=86400, immutable"})


# ---------- Return reports ----------

@app.get("/rentals/{rental_id}/report", response_model=ReturnReport)
def get_report(rental_id: str, authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/return_report.json")
    _party(authorization, rental_id)
    return reports.get_for_rental(rental_id)


@app.post("/reports/{report_id}/damages/{damage_id}/review", response_model=ReturnReport)
def review_damage(report_id: str, damage_id: str, req: ReviewDamageRequest, authorization: Auth = None):
    if settings.mock:
        return load_fixture("gateway/return_report.json")
    office = _office_of(authorization, _report_rental(report_id))
    return reports.review_damage(report_id, damage_id, req.confirmed, req.repair_cost_sar, office_user_id=office.user_id)


@app.post("/reports/{report_id}/approve", response_model=ReturnReport)
def approve_report(report_id: str, authorization: Auth = None):
    if settings.mock:
        return _report(ReportStatus.awaiting_renter, approved_by="U-101")
    return reports.approve(report_id, office_user_id=_office_of(authorization, _report_rental(report_id)).user_id)


class ResolveRequest(BaseModel):
    """Gateway-only body (not in contracts yet): the amount the office and the renter agreed on."""
    amount_sar: float = Field(ge=0)


@app.post("/reports/{report_id}/resolve", response_model=ReturnReport)
def resolve_dispute(report_id: str, req: ResolveRequest, authorization: Auth = None):
    """Office: answer a dispute with the agreed amount (0 drops the claim)."""
    if settings.mock:
        return _report(ReportStatus.awaiting_renter if req.amount_sar else ReportStatus.closed, approved_by="U-101")
    return reports.resolve_dispute(report_id, _office_of(authorization, _report_rental(report_id)).user_id,
                                   req.amount_sar)


@app.post("/reports/{report_id}/dispute", response_model=ReturnReport)
def dispute_report(report_id: str, req: DisputeRequest, authorization: Auth = None):
    if settings.mock:
        return _report(ReportStatus.disputed, approved_by="U-101", dispute_reason=req.reason)
    renter = _renter_of(authorization, _report_rental(report_id))
    return reports.dispute(report_id, renter_id=renter.user_id, reason=req.reason)


# ---------- Payments (mocked provider) ----------

@app.post("/payments", response_model=Payment)
def pay(req: PaymentRequest, authorization: Auth = None):
    """Booking: rental total. Return report: report total, then report and rental are closed."""
    if settings.mock:
        amount = load_fixture("gateway/rental.json")["total_sar"] if req.purpose.value == "booking" else load_fixture("gateway/return_report.json")["renter_total_sar"]
        return {**load_fixture("gateway/payment.json"), "rental_id": req.rental_id, "purpose": req.purpose.value, "amount_sar": amount}
    return payments.pay(req, renter_id=_renter_of(authorization, req.rental_id).user_id)


@app.post("/payments/{payment_id}/refund", response_model=Payment)
def refund(payment_id: str, authorization: Auth = None):
    if settings.mock:
        return {**load_fixture("gateway/payment.json"), "payment_id": payment_id, "status": PaymentStatus.refunded.value}
    with db.session() as s:
        rental_id = db._get(s, PaymentRow, payment_id, "payment").rental_id
    _office_of(authorization, rental_id)
    return payments.refund(payment_id)


# ---------- Ask AJEER ----------

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, authorization: Auth = None):
    """Voice is turned into text in the browser; this route always receives text.
    About a rental: only its renter or its office (the agent reads the booking)."""
    if settings.mock:
        return load_fixture("gateway/chat.json" if req.rental_id else "gateway/chat_search.json")
    user = None
    if req.rental_id:
        user, _ = _party(authorization, req.rental_id)
    elif authorization:
        try:
            user = auth.read_token(authorization)
        except auth.AuthError:
            user = None  # the marketplace chat works without a login; an old token just means "not logged in"
    return agent.run(req, user)
