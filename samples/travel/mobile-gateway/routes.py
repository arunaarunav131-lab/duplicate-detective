from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/m")


class Reservation(BaseModel):
    reservation_id: str
    hotel_id: str
    room_type: str
    arrival: str
    departure: str
    status: str


class NewReservation(BaseModel):
    guest_id: str
    hotel_id: str
    room_type: str
    arrival: str
    departure: str


class HotelCard(BaseModel):
    hotel_id: str
    name: str
    stars: int
    facilities: list[str]


class Feedback(BaseModel):
    guest_id: str
    rating: int
    comment: str


@router.get("/reservations/{reservation_id}", response_model=Reservation)
def reservation_details(reservation_id: str):
    """Reservation screen."""


@router.post("/reservations", response_model=Reservation)
def reserve_room(body: NewReservation):
    """Reserve a room."""


@router.delete("/reservations/{reservation_id}")
def cancel_reservation(reservation_id: str):
    """Cancel a reservation from the app."""


@router.get("/trips")
def my_trips(guest_id: str) -> list[Reservation]:
    """Past and upcoming stays of the signed-in guest."""


@router.get("/hotel-info/{hotel_id}", response_model=HotelCard)
def hotel_info(hotel_id: str):
    """Hotel screen: name, stars and facilities."""


@router.post("/hotel-info/{hotel_id}/feedback")
def rate_stay(hotel_id: str, body: Feedback):
    """Rate a hotel after the stay."""


@router.get("/points/{member_id}")
def points(member_id: str):
    """Points balance for the home screen."""
