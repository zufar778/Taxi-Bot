# Test queries

# pyrefly: ignore [missing-import]
import httpx
from datetime import datetime, timedelta

async def test_create_order():
    payload = {
        "departure_district": "Urganch",
        "destination_district": "Tashkent",
        "departure_time": (datetime.now() + timedelta(minutes=20)).isoformat(),
        "seats": 2,
        "phone": "+998901234567",
        "is_urgent": False,
        "comment": "Klimat bor. Tezroq"
    }
    
    headers = {
        "accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": "Bearer YOUR_TOKEN_HERE" # Token kerak bo'lsa qo'shing
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post("http://localhost:8000/api/orders", json=payload, headers=headers)
            print(f"Status: {response.status_code}")
            print(response.json())
    except Exception as e:
        print(e)

# Run the test
import asyncio
asyncio.run(test_create_order())