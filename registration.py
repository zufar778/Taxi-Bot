# pyrefly: ignore [missing-import]
from aiogram.fsm.state import State, StatesGroup

class RegistrationStates(StatesGroup):
    choosing_language = State()
    choosing_role = State()
    entering_name = State()
    choosing_car = State()
    entering_car_number = State()
    uploading_car_photo = State()
    sharing_phone = State()
