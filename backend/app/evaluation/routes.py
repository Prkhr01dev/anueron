"""How accurate the product is (FR-15). The same for every business, and without their data."""

from fastapi import APIRouter

from app.core.deps import SettingsDep
from app.evaluation.schemas import Accuracy
from app.evaluation.service import read_accuracy
from app.identity.access import Staff

router = APIRouter(tags=["accuracy"])


# Not async: it reads files, so it runs in a thread.
@router.get("/accuracy")
def get_accuracy(_: Staff, settings: SettingsDep) -> Accuracy:
    return read_accuracy(settings.eval_dir)
