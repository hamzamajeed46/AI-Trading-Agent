from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from db.models import User
from db.session import get_db
from services.forward_test_service import (
    list_forward_test_calls,
    run_forward_test_scoring_background,
)

router = APIRouter(tags=["forward testing"])


@router.get("/forward-test/calls")
def get_forward_test_calls(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    background_tasks.add_task(run_forward_test_scoring_background)
    return list_forward_test_calls(db, current_user.id)
