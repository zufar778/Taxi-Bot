# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional
from app.models.user import UserRole, UserStatus
from app.models.trip import TripStatus
from app.models.order import OrderStatus

# --- Auth ---
class LoginRequest(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

# --- User ---
class UserBase(BaseModel):
    telegram_id: int
    fullname: str
    phone: Optional[str] = None
    role: UserRole = UserRole.PASSENGER
    status: UserStatus = UserStatus.ACTIVE
    is_online: bool = False
    car_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    created_at: datetime
    class Config:
        from_attributes = True

# --- Order ---
class OrderBase(BaseModel):
    passenger_id: int
    trip_id: int
    seats_count: int
    passenger_phone: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class OrderCreate(OrderBase):
    pass

class OrderResponse(OrderBase):
    id: int
    status: OrderStatus
    created_at: datetime
    passenger_name: Optional[str] = None
    from_district: Optional[str] = None
    to_district: Optional[str] = None
    car_type: Optional[str] = None
    driver_name: Optional[str] = None
    record_type: str = "order"
    class Config:
        from_attributes = True


class AdminOrderItem(BaseModel):
    """Buyurtma yoki qidiruv (joy topilmadi) — admin panel uchun."""
    id: int
    record_type: str  # order | search
    passenger_id: int
    trip_id: Optional[int] = None
    seats_count: int
    passenger_phone: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    status: str
    created_at: datetime
    passenger_name: Optional[str] = None
    from_district: Optional[str] = None
    to_district: Optional[str] = None
    car_type: Optional[str] = None
    driver_name: Optional[str] = None

# --- Trip ---
class TripBase(BaseModel):
    driver_id: int
    from_district: str
    to_district: str
    seats_total: int
    seats_available: int
    car_type: str
    departure_time: datetime
    price: Optional[int] = 25000

class TripCreate(TripBase):
    pass

class TripPriceUpdate(BaseModel):
    price: int = Field(..., ge=0)

class TripResponse(TripBase):
    id: int
    status: TripStatus
    created_at: datetime
    orders: List[OrderResponse] = []
    class Config:
        from_attributes = True

# --- Stats & Dashboard ---
class RouteStat(BaseModel):
    route: str
    count: int

class DriverStat(BaseModel):
    driver_id: int
    fullname: str
    phone: Optional[str]
    trips_count: int

class DashboardStats(BaseModel):
    total_users: int
    total_drivers: int
    total_active_trips: int
    total_bookings: int
    most_active_routes: List[RouteStat]
    top_drivers: List[DriverStat]

# --- Settings ---
class SettingsResponse(BaseModel):
    contact_title: str
    contact_phone: str
    contact_telegram: str
    contact_description: str

class SettingsUpdate(BaseModel):
    contact_title: str = Field(..., max_length=100)
    contact_phone: str = Field(..., max_length=50)
    contact_telegram: str = Field(..., max_length=100)
    contact_description: str = Field(..., max_length=500)

