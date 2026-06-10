# pyrefly: ignore [missing-import]
from fastapi import APIRouter, Depends, HTTPException, status
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select

from app.database import get_db
from app.models.setting import BotSetting
from app.api.schemas import SettingsResponse, SettingsUpdate
from app.api.security import get_current_admin

router = APIRouter(prefix="/api/settings", tags=["settings"])

@router.get("", response_model=SettingsResponse)
async def get_settings(
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    result = await db.execute(select(BotSetting))
    settings_list = result.scalars().all()
    
    # Create dict mapping key -> value
    settings_dict = {s.key: s.value for s in settings_list}
    
    # Return with fallback to default if any key is missing
    return SettingsResponse(
        contact_title=settings_dict.get("contact_title", "📞 Aloqa bo'limi"),
        contact_phone=settings_dict.get("contact_phone", "+998 99 123 45 67"),
        contact_telegram=settings_dict.get("contact_telegram", "@xorazm_taxi_admin"),
        contact_description=settings_dict.get("contact_description", "Tizim faqat Xorazm tumanlari uchun ishlaydi.")
    )

@router.put("", response_model=SettingsResponse)
async def update_settings(
    payload: SettingsUpdate,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    updates = {
        "contact_title": payload.contact_title,
        "contact_phone": payload.contact_phone,
        "contact_telegram": payload.contact_telegram,
        "contact_description": payload.contact_description
    }
    
    for key, value in updates.items():
        result = await db.execute(select(BotSetting).where(BotSetting.key == key))
        setting = result.scalar_one_or_none()
        
        if setting:
            setting.value = value
        else:
            setting = BotSetting(key=key, value=value, description=f"{key} setting")
            db.add(setting)
            
    await db.commit()
    return SettingsResponse(**updates)
