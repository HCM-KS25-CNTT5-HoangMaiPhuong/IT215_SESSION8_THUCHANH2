from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Literal
import re

app = FastAPI()

# DỮ LIỆU MẪU

assets = [
    {
        "id": 1,
        "serial_number": "SN-MAC-01",
        "model": "MacBook Pro M3",
        "stock_available": 5,
        "status": "READY",
    },
    {
        "id": 2,
        "serial_number": "SN-DELL-02",
        "model": "Dell UltraSharp 27",
        "stock_available": 10,
        "status": "READY",
    },
    {
        "id": 3,
        "serial_number": "SN-THINK-03",
        "model": "ThinkPad X1 Carbon",
        "stock_available": 0,
        "status": "REPAIRING",
    },
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12,
    }
]

# DTO


class AssetCreate(BaseModel):
    serial_number: str
    model: str = Field(min_length=2, max_length=255)
    stock_available: int = Field(ge=0)
    status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]


class AssetUpdate(BaseModel):
    serial_number: str
    model: str = Field(min_length=2, max_length=255)
    stock_available: int = Field(ge=0)
    status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]


class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(gt=0)
    start_date: str
    duration_months: int = Field(ge=1, le=12)


# HÀM HỖ TRỢ

EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"


def get_asset_by_id(asset_id):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset
    return None


def is_duplicate_serial(serial, ignore_id=None):
    for asset in assets:
        if asset["serial_number"].lower() == serial.lower():
            if ignore_id is None or asset["id"] != ignore_id:
                return True
    return False


# CRUD ASSETS


@app.post("/assets")
def create_asset(asset: AssetCreate):

    if is_duplicate_serial(asset.serial_number):
        raise HTTPException(status_code=400, detail="Serial number already exists")

    new_asset = asset.model_dump()
    new_asset["id"] = len(assets) + 1

    assets.append(new_asset)

    return new_asset


@app.get("/assets")
def get_assets(
    keyword: str | None = Query(default=None),
    status: str | None = Query(default=None),
    min_stock: int | None = Query(default=None),
):
    result = assets

    if keyword:
        keyword = keyword.lower()
        result = [
            asset
            for asset in result
            if keyword in asset["serial_number"].lower()
            or keyword in asset["model"].lower()
        ]

    if status:
        result = [asset for asset in result if asset["status"] == status]

    if min_stock is not None:
        result = [asset for asset in result if asset["stock_available"] >= min_stock]

    return result


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int):

    asset = get_asset_by_id(asset_id)

    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    return asset


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, asset_update: AssetUpdate):

    asset = get_asset_by_id(asset_id)

    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    if is_duplicate_serial(asset_update.serial_number, asset_id):
        raise HTTPException(status_code=400, detail="Serial number already exists")

    asset.update(asset_update.model_dump())

    return asset


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):

    asset = get_asset_by_id(asset_id)

    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    assets.remove(asset)

    return {"message": "Asset deleted successfully"}


# CRUD ALLOCATIONS


@app.post("/allocations")
def create_allocation(allocation: AllocationCreate):

    asset = get_asset_by_id(allocation.asset_id)

    # Kiểm tra asset tồn tại
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Trạng thái READY
    if asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Asset is not ready")

    # Kiểm tra tồn kho
    if allocation.allocated_quantity > asset["stock_available"]:
        raise HTTPException(status_code=400, detail="Not enough stock available")

    # Kiểm tra email Regex
    if not re.match(EMAIL_REGEX, allocation.employee_email):
        raise HTTPException(status_code=400, detail="Invalid email format")

    # Trừ tồn kho
    asset["stock_available"] -= allocation.allocated_quantity

    # Nếu hết hàng thì đổi trạng thái
    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    new_allocation = allocation.model_dump()
    new_allocation["id"] = len(allocations) + 1

    allocations.append(new_allocation)

    return new_allocation


@app.get("/allocations")
def get_allocations():
    return allocations
