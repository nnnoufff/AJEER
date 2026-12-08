"""Gateway service — Member 4. Routes are ready; implement the modules they call.

In mock mode every route returns its fixture from contracts/fixtures/gateway/ (search from decision/).
"""

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import FastAPI, File, Form, Header, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.common import Car, CarCategory, View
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
    LoginRequest,
    LoginResponse,
    MaintenanceResponse,
    OfficeDashboard,
    Payment,
    PaymentRequest,
    PaymentStatus,
    PhotoRecord,
    PhotoStage,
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

from app import auth, db, deposit, maintenance, payments, reports, reputation, storage
from app.agent import agent
from app.clients import ServiceError, policy_terms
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
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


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


@app.post("/companies/{company_id}/cars", response_model=Car)
def add_car(company_id: str, car: Car, authorization: Auth = None):
    if settings.mock:
        return car
    auth.require_office_of(authorization, company_id)
    return db.add_car(company_id, car)


@app.post("/cars/{car_id}/status", response_model=Car)
def set_car_status(car_id: str, req: CarStatusRequest, authorization: Auth = None):
    if settings.mock:
        cars = load_fixture("gateway/cars.json")["cars"]
        car = next((c for c in cars if c["car_id"] == car_id), cars[0])
        return {**car, "status": req.status.value}
    auth.require_office_of(authorization, db.get_car(car_id).company_id)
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


@app.post("/rentals/{rental_id}/pickup/acknowledge", response_model=Rental)
def acknowledge_pickup(rental_id: str, authorization: Auth = None):
    """Renter acknowledged the pickup report -> active."""
    if settings.mock:
        return _rental(RentalStatus.active)
    _renter_of(authorization, rental_id)
    return db.set_rental_status(rental_id, RentalStatus.active)


@app.post("/rentals/{rental_id}/photos", response_model=PhotoRecord)
async def upload_photo(
    rental_id: str,
    stage: PhotoStage = Form(...),
    view: View = Form(...),
    taken_at: datetime = Form(...),
    lat: float = Form(...),
    lng: float = Form(...),
    device_id: str = Form(...),
    photo: UploadFile = File(...),
    authorization: Auth = None,
):
    if settings.mock:
        return load_fixture("gateway/photo.json")
    _party(authorization, rental_id)  # the renter takes the photos; the office may too
    return storage.lock_photo(rental_id, stage, view, await photo.read(), taken_at, lat, lng, device_id)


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
        file = storage.file_path(storage.URL_PREFIX + path)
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
    if req.rental_id:
        _party(authorization, req.rental_id)
    return agent.run(req)
